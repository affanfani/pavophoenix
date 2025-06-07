import locale
from datetime import datetime
import re
from urllib.parse import urlparse, parse_qs

from sqlalchemy.orm import aliased, contains_eager, joinedload
from sqlalchemy import func, or_, and_
from sqlalchemy.dialects import mysql

from sqlalchemy.orm import Session

from app.models.application.application import Application
from app.models.application.application_status import ApplicationStatus
from app.models.application.endorsement import Endorsement
from app.models.application.policy import Policy
from app.models.line_of_business import LineOfBusiness
from app.models.application.quote import Quote
from app.models.application.application_file import ApplicationFile
from app.models.contact import Contact
from app.models.insured import Insured
from app.models.application.application_notes import ApplicationNote
from app.models.application.application_disbursements import ApplicationDisbursement

from app.services.endorsement import EndorsementService
from app.services.insured import InsuredService
from app.services.policy import PolicyService
from app.services.providers.provider import ProviderService
from app.services.quote import QuoteService
from app.services.finance_application import FinanceApplicationService

from app.schemas.application import ApplicationRequestDTO, EndorsementRequestDTO, ApplicationResponseDTO, ApplicationListResponseDTO, ApplicationFilesListResponseDTO, ApplicationFileRequestDTO, ApplicationFileResponseDTO,ApplicationNoteCreateDTO,ApplicationDisbursementDTO
from app.schemas.insured import InsuredDTO
from app.templates.send_quotes import body_data, finance_option_card
from app.templates.application_notes_notification import new_note_email_body

from app.utils.constants import Constants
from app.utils.exceptions import NotFoundException
from app.utils.email import EmailQueue
from app.utils.aws import generate_presigned_url
from app.utils.strings import generate_uid

from app.core.log import logger

class ApplicationService:
    
    def __init__(self, db: Session, application: ApplicationRequestDTO = None):
        self.db = db
        self.application = application
    
    def extract_s3_object_key_from_url(self, url: str) -> str:
        """
        Extract S3 object key from either a presigned URL or a regular S3 URL.
        Returns the object key that can be used to generate fresh presigned URLs.
        """
        # Simplified validation: return early if not a URL
        if not url or not url.startswith(("http://", "https://")):
            return url
            
        try:
            parsed_url = urlparse(url)
            
            # Handle s3.amazonaws.com URLs
            if 's3.amazonaws.com' in parsed_url.netloc:
                # URL format: https://bucket-name.s3.amazonaws.com/object-key
                # or https://s3.amazonaws.com/bucket-name/object-key
                path = parsed_url.path.lstrip('/')
                if parsed_url.netloc.startswith('s3.amazonaws.com'):
                    # Format: https://s3.amazonaws.com/bucket-name/object-key
                    parts = path.split('/', 1)
                    return parts[1] if len(parts) > 1 else path
                else:
                    # Format: https://bucket-name.s3.amazonaws.com/object-key
                    return path
            
            # Handle s3 regional URLs
            elif '.s3.' in parsed_url.netloc:
                # URL format: https://bucket-name.s3.region.amazonaws.com/object-key
                path = parsed_url.path.lstrip('/')
                return path
                
            # Handle presigned URLs - extract the object key from the path
            elif parsed_url.path:
                # Remove leading slash and any bucket name if present
                path = parsed_url.path.lstrip('/')
                return path
                
        except Exception as e:
            logger.error(f"Error extracting S3 object key from URL {url}: {e}")
            # If extraction fails, return the original URL
            return url
            
        return url

    async def get(self, application_uid: str, with_id=False) -> ApplicationResponseDTO:
        application = (
            self.db.query(Application)
            .filter(Application.application_uid == application_uid, Application.deleted_at.is_(None))
            .options(
                joinedload(Application.application_statuses),
            )
            .order_by(Application.version_id.desc())
            .first()
        )
        
        if application is None:
            raise NotFoundException("Application not found")
        
        application_dto = await self.convert_to_dto(application, with_id)

        return application_dto.dict()
    
    async def create(self) -> ApplicationResponseDTO:
        
        new_application = await self.add_application(self.application)

        return ApplicationResponseDTO(
            uid=new_application["uid"],
            type=self.application.type,
            partner_uid=self.application.partner_uid,
            agency_uid=self.application.agency_uid,
            insured=self.application.insured,
            policies=new_application["policies"],
            quotes=new_application["quotes"],
            insured_signature_email=self.application.insured_signature_email
        ).dict()
    
    async def update_status(self, application_id: str, status: str):
        application_status = ApplicationStatus(
            application_id=application_id,
            status=status
        )
        self.db.add(application_status)
        self.db.commit()
    
    async def update_application_status(self, application_uid: str, status: str):

        application = (
            self.db.query(Application)
            .filter(
                Application.application_uid == application_uid,
                Application.deleted_at.is_(None))
            .order_by(Application.version_id.desc()).first()
        )
        if application:
            application_status = ApplicationStatus(
                application_id=application.id,
                status=status
            )
            self.db.add(application_status)
            self.db.commit()
    
    async def list(self, request) -> ApplicationListResponseDTO:
        
        limit = request.limit if request.limit is not None else 1000
        offset = request.offset if request.offset is not None else 0
        count = request.count if request.count is not None else False

        filter = request.filter if request.filter is not None else {}
        filter_search = f"%{filter.get('search', '')}%"
        
        filter_provider = f"%{filter.get('provider', '')}%"
        filter_status = filter.get('status', '')
        
        InsuredAlias = aliased(Insured)
        PolicyAlias = aliased(Policy)
        QuoteAlias = aliased(Quote)
        
        query = self.db.query(Application)

        # Create a subquery to get the maximum version_id for each application_uid
        max_version_subquery = (
            self.db.query(
                Application.application_uid,
                func.max(Application.version_id).label('max_version_id')
            )
            .group_by(Application.application_uid)
            .subquery()
        )

        query = query.join(max_version_subquery, and_(
            Application.application_uid == max_version_subquery.c.application_uid,
            Application.version_id == max_version_subquery.c.max_version_id
        ))
        query = query.join(InsuredAlias, and_(Application.insured_uid == InsuredAlias.insured_uid, InsuredAlias.deleted_at == None))
        query = query.outerjoin(PolicyAlias, and_(Application.id == PolicyAlias.application_id, PolicyAlias.deleted_at == None))
        query = query.outerjoin(QuoteAlias, and_(Application.id == QuoteAlias.application_id, QuoteAlias.deleted_at == None))
        
        query = query.filter(Application.deleted_at.is_(None))
        
        # Apply broker email filter
        if filter.get('broker_email'):
            if filter.get('broker_email', '') == "hello@pavoinsure.com":
                pass
            else:
                query = query.filter(Application.agency_uid == request.agency_uid)
                query = query.filter(Application.broker_email.ilike(f"%{filter.get('broker_email', '')}%"))
        else:
            query = query.filter(Application.agency_uid == request.agency_uid)    
        
        # Apply search filter
        if filter.get('search'):
            filter_search = f"%{filter.get('search', '')}%"
            query = query.filter(InsuredAlias.name.ilike(filter_search))

        # Apply provider filter
        if filter.get('provider'):
            query = query.join(Quote).filter(Quote.provider.ilike(filter_provider))

        query = query.options(
            contains_eager(Application.insured, alias=InsuredAlias),
            contains_eager(Application.policies, alias=PolicyAlias),
            contains_eager(Application.quotes, alias=QuoteAlias)
        )
        
        query = query.order_by(Application.created_at.desc())
        query = query.offset(offset)
        query = query.limit(limit)

        applications = query.all()

        latest_statuses_dict = self.get_latest_statuses_dict()

        filtered_applications = []
        for app in applications:
            if app.id in latest_statuses_dict:
                status = latest_statuses_dict.get(app.id)
                app.status = "created" if status.status == "updated" else status.status
            else:
                app.status = "created"

            # Add to the filtered list if it matches the filter_status or if no filter_status is provided
            if not filter_status or app.status == filter_status:
                filtered_applications.append(app)

        applications_list = []
        for application in filtered_applications:
            insured_service = InsuredService(self.db)
            insured_dto = insured_service.to_dto(application.insured)

            policy_service = PolicyService(self.db)
            policies_dto = policy_service.to_dto(application.policies)

            only_accepted = False
            if not application.status == "created":
                only_accepted = True
            quote_service = QuoteService(self.db)
            quotes_dto = quote_service.to_dto(application.quotes, only_accepted=only_accepted)

            application_dto = ApplicationResponseDTO(
                uid=application.application_uid,
                type=application.application_type,
                partner_uid=application.partner_uid,
                agency_uid=application.agency_uid,
                status=application.status,
                insured=insured_dto,
                policies=policies_dto,
                quotes=quotes_dto,
                broker_email=application.broker_email,
                insured_signature_email=application.insured_signature_email
            )
            
            applications_list.append(application_dto)

        return ApplicationListResponseDTO(
            count=len(applications_list),
            applications=applications_list
        )
    
    async def send_quotes(self, application_uid: str, email=None):
        application = (
            self.db.query(Application)
            .join(Insured, Application.insured_uid == Insured.insured_uid)
            .join(Contact, Insured.contact_uid == Contact.contact_uid)
            .filter(
                Application.application_uid == application_uid,
                Application.deleted_at.is_(None)
            )
            .options(
                joinedload(Application.insured).joinedload(Insured.contact)
            )
            .order_by(Application.version_id.desc())
            .first()
        )
        
        quotes = (self.db.query(Quote)
            .filter(
                Quote.application_id == application.id,
                Quote.deleted_at.is_(None),
                Quote.status == "selected"
            )
            .options(
                joinedload(Quote.provider)
            )
            .all()
        )
        if quotes is None:
            raise NotFoundException("Quotes not found")
        
        try:
            locale.setlocale(locale.LC_ALL, 'en_US.UTF-8')
        except locale.Error:
            locale.setlocale(locale.LC_ALL, 'en_US')
        
        logo_name= f"{application.agency_uid}_logo"
        possible_logo_names = [f"{logo_name}.png", f"{logo_name}.jpg", f"{logo_name}.jpeg"]
        for logo_name in possible_logo_names:
            agency_logo = await generate_presigned_url(logo_name)
            if agency_logo:
                break

        if agency_logo:
            agency_logo_html = f'<div class="logo"><img src="{agency_logo}" alt="{application.agency.name}" /></div>'
        else:
            agency_logo_html = f'<div>{application.agency.name}</div>'
        
        finance_options_content = ""
        for quote in quotes:
            due_at_signing = locale.currency(quote.due_at_signing, grouping=True)
            payment_amount = locale.currency(quote.payment_amount, grouping=True)
            card_data = finance_option_card.format(
                provider_image="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/"+quote.provider.short_name.lower()+".png",
                provider_name=quote.provider.name,
                due_at_signing=due_at_signing,
                payment_amount=payment_amount,
                number_of_payments=quote.number_of_payments,
            )
            finance_options_content += card_data

        email_content = body_data.format(
            insured_name=application.insured.name,
            agency_logo_html=agency_logo_html,
            email_content=finance_options_content,
            broker_email=application.broker_email,
            year=str(datetime.now().year)
        )
        email_queue = EmailQueue()
    
        if not email:  
            email = application.insured.contact.email
    
        email_queue.send_message(email, "Your premium finance options", email_content)
    
    async def add_application(self, application: ApplicationRequestDTO):
        # Create Insured
        insured_service = InsuredService(self.db, self.application.insured)
        insured = insured_service.create()
        insured_uid = insured.insured_uid
        
        # Create Application
        if application.uid is None:
            application_uid = generate_uid("app")
            agency_uid = self.application.agency_uid
            broker_email = self.application.broker_email
            custom_amount = False
            confirmation_date = self.application.confirmation_date
            version_id = 1
        else:
            application_uid = application.uid
            previous_application = (
                self.db.query(Application)
                .filter(
                    Application.application_uid == application.uid,
                    Application.deleted_at.is_(None)
                )
                .order_by(Application.version_id.desc())
                .first()
            )
            version_id = previous_application.version_id + 1
            agency_uid = previous_application.agency_uid
            custom_amount = previous_application.custom_amount
            broker_email = previous_application.broker_email
            confirmation_date = self.application.confirmation_date
        
        application_attributes = {
            "application_uid": application_uid,
            "version_id": version_id,
            "application_type": self.application.type,
            "partner_uid": self.application.partner_uid,
            "agency_uid": agency_uid,
            "broker_email": broker_email,
            "insured_uid": insured_uid,
            "abandoned": False,
            "confirmation_date": confirmation_date,
            "custom_amount": custom_amount,
            "created_by": self.application.created_by,

        }
        

        if self.application.insured_signature_email is None:
            application_attributes["insured_signature_email"] = self.application.insured.contact.email
        else:
            application_attributes["insured_signature_email"] = self.application.insured_signature_email

        application = Application(**application_attributes)
        self.db.add(application)
        self.db.flush()
        application_id = application.id

        # Create Application Status
        application_status = ApplicationStatus(
            application_id=application_id,
            status="created"
        )
        self.db.add(application_status)
        self.db.commit()

        new_policies = []
        # Create Policies
        for policy in self.application.policies:
            policy_service = PolicyService(self.db, policy=policy)
            new_policy = policy_service.create(application_id)
            new_policies.append(new_policy.dict())

        self.db.commit()

        # Create Finance Application Object
        fa_service = FinanceApplicationService(self.db, application_id)
        finance_application = fa_service.create()
        
        # Create Quotes
        quote_service = QuoteService(self.db, finance_application)
        quotes = await quote_service.create_quotes()

        if not quotes:
            logger.info(f"Quotes could not be created for application {application_id}")
            quotes = []

        return {
            "id": application_id,
            "uid": application_uid,
            "policies": new_policies,
            "quotes": quotes,
        }

    async def convert_to_dto(self, application: Application, with_id=False) -> ApplicationResponseDTO:
        
        latest_statuses_dict = self.get_latest_statuses_dict()

        if application.id in latest_statuses_dict:
            status = latest_statuses_dict.get(application.id)
            application_status = "created" if status.status == "updated" else status.status
        else:
            application_status = "created"
        
        insured_service = InsuredService(self.db)
        insured = insured_service.get(application.insured_uid)
        if insured is None:
            raise NotFoundException(f"No insured found not found for application ID {application.id}")
        insuredDTO = insured_service.to_dto(insured)

        policy_service = PolicyService(self.db)
        policies = policy_service.get_policies_by_application_id(application.id)
        if policies is None:
            raise NotFoundException(f"No policies not found for application ID {application.id}")
        policiesDTO = policy_service.to_dto(policies)
        logger.info(f"Policies: {policiesDTO}")

        only_accepted = False
        if not application_status == "created":
            only_accepted = True

        logger.info(f"Only accepted: {only_accepted}")
        quote_service = QuoteService(self.db)
        quotes = quote_service.get_quotes_by_application_id(application.id)
        logger.info(f"Quotes: {quotes}")
    
        payment_url = None
        accepted_quote = None
        for quote in quotes:
            logger.info("Quote Status: ", quote.status)
            logger.info("Quote Endorsement: ", quote.endorsement_uid)
            logger.info("Quote URL: ", quote.quote_url)
            if quote.status == "accepted" and quote.endorsement_uid is None:
                accepted_quote = quote
            quote_uid = quote.quote_uid

            
            if not quote.provider_uid == "prov_2iSLb4MAyRpPBOHVDaOk1aBKSPa":
                await quote_service.refresh(quote_uid)

        if accepted_quote:
            # Create Finance Application Object
            fa_service = FinanceApplicationService(self.db, application.id)
            finance_application = fa_service.create()

            logger.info("Accepted Quote: ", accepted_quote.quote_id)
            logger.info("Quote Provider: ", accepted_quote.provider.provider_uid)
            # define the payment URL
            provider_service = ProviderService(self.db, accepted_quote.provider)
            payment_url = await provider_service.get_payment_url(finance_application, accepted_quote.quote_id)
            print("Payment URL: ", payment_url)
        
        if quotes is None:
            raise NotFoundException(f"No Quotes found for application ID {application.id}")
        quotesDTO = quote_service.to_dto(quotes, only_accepted=only_accepted)

        endorsement_service = EndorsementService(self.db)
        endorsements = endorsement_service.get_endorsements(application.id)
        
        application_response_data = {
            "uid": application.application_uid,
            "type": application.application_type,
            "partner_uid": application.partner_uid,
            "agency_uid": application.agency_uid,
            "insured_uid": application.insured_uid,
            "insured": insuredDTO,
            "policies": policiesDTO,
            "quotes": quotesDTO,
            "endorsements": endorsements,
            "broker_email": application.broker_email,
            "insured_signature_email": application.insured_signature_email,
            "status": application_status,
            "custom_amount": application.custom_amount,
            "payment_url": payment_url
        }

        if with_id:
            application_response_data["id"] = application.id

        return ApplicationResponseDTO(**application_response_data)
    
    def get_latest_statuses_dict(self):
        latest_status_subquery = (
            self.db.query(
                ApplicationStatus.application_id,
                func.max(ApplicationStatus.created_at).label("latest_created_at")
            )
            .group_by(ApplicationStatus.application_id)
            .subquery()
        )
        
        latest_statuses = (
            self.db.query(ApplicationStatus)
            .join(
                latest_status_subquery,
                and_(
                    ApplicationStatus.application_id == latest_status_subquery.c.application_id,
                    ApplicationStatus.created_at == latest_status_subquery.c.latest_created_at
                )
            )
            .all()
        )

        return {status.application_id: status for status in latest_statuses}
    
    async def get_files(self, application_uid: str):
        """
        Retrieve all files for an application with fresh presigned URLs.
        """
        application = (
            self.db.query(Application).filter(Application.application_uid == application_uid).options(
                joinedload(Application.application_files)
            ).first()
        )
        
        if not application:
            raise NotFoundException(f"Application not found for UID: {application_uid}")
        
        files_response = []
        for file in application.application_files or []:
            try:
                # Generate fresh presigned URL from stored S3 object key
                fresh_url = await generate_presigned_url(file.url) if file.url else None
                
                if not fresh_url and file.url:
                    logger.warning(f"Failed to generate presigned URL for file {file.id} with key: {file.url}")
                
                files_response.append({
                    "id": file.id,
                    "application_id": file.application_id,
                    "name": file.name,
                    "type": file.type,
                    "url": fresh_url,  # Return freshly generated presigned URL
                    "created_at": file.created_at.isoformat()
                })
            except Exception as e:
                logger.error(f"Error processing file {file.id}: {e}")
                # Include file without URL rather than failing completely
                files_response.append({
                    "id": file.id,
                    "application_id": file.application_id,
                    "name": file.name,
                    "type": file.type,
                    "url": None,
                    "created_at": file.created_at.isoformat()
                })
        
        return ApplicationFilesListResponseDTO(
            count=len(files_response),
            files=files_response
        )
        
    async def save_file(self, file_data: ApplicationFileRequestDTO):
        """
        Save a file record for an application with dynamic URL generation.
        
        Extracts S3 object key from the provided URL and stores only the key,
        then generates a fresh presigned URL for the response.
        """
        application = self.db.query(Application).filter(Application.application_uid == file_data.application_uid).first()

        if not application:
            raise NotFoundException(f"Application not found for UID: {file_data.application_uid}")
        
        # Extract S3 object key from the provided URL (which might be a presigned URL)
        s3_object_key = self.extract_s3_object_key_from_url(file_data.url)
        
        if not s3_object_key:
            logger.warning(f"Empty S3 object key extracted from URL: {file_data.url}")
        
        try:
            # Create and save the file record
            file = ApplicationFile(
                application_id=application.id,
                name=file_data.name,
                type=file_data.type,
                url=s3_object_key  # Store only the S3 object key, not the full presigned URL
            )
            self.db.add(file)
            self.db.commit()
            self.db.refresh(file)  # Refresh to get generated fields like created_at

            # Generate fresh presigned URL for the response
            fresh_url = await generate_presigned_url(s3_object_key) if s3_object_key else None
            
            if not fresh_url and s3_object_key:
                logger.warning(f"Failed to generate presigned URL for saved file {file.id} with key: {s3_object_key}")

            return ApplicationFileResponseDTO(
                id=file.id,
                application_id=file.application_id,
                name=file.name,
                type=file.type,
                url=fresh_url,  # Return freshly generated presigned URL
                created_at=file.created_at.isoformat()
            )
            
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error saving file for application {file_data.application_uid}: {e}")
            raise

    def delete_file(self, file_id: int):

        file = self.db.query(ApplicationFile).get(file_id) 
        self.db.delete(file)
        self.db.commit()
        return "File Deleted Successfully"
    
    def update_application_file_type(self, file_id: int, new_type: str):

        file = self.db.query(ApplicationFile).get(file_id)

        if not file:
            raise NotFoundException("File not found")

        # Update the field
        file.type = new_type

        # Commit the changes
        self.db.commit()

        return "File Updated Successfully"

    async def create_application_note(self, note_data: ApplicationNoteCreateDTO):

        application_id, application_uid_for_email = await self.check_instance(note_data.application_uid)

        new_note = ApplicationNote(
            application_id=application_id,
            description=note_data.text,
            created_by=note_data.user_id,
            is_admin= note_data.is_admin,
            created_at=datetime.now(),
        )

        self.db.add(new_note)
        self.db.commit()


        if isinstance(note_data.application_uid, str) and note_data.application_uid.startswith("app_"):
            email_content = new_note_email_body.format(
                agent_name=note_data.name,
                agency_name=note_data.agency_name,
                application_uid=application_uid_for_email,
                note_description=note_data.text,
            )

            email_queue = EmailQueue()
            email_queue.send_message(
                "hello@pavoinsure.com",
                "New Note Created Regarding Application",
                email_content
            )
        return new_note

    async def get_application_notes(self, application_uid: str):
        print(application_uid, "the application uid")

        # Checking about application_uid from the admin_portal or prtal
        if isinstance(application_uid, str) and application_uid.startswith("app_"):
            application = await self.get(application_uid, with_id=True)
            if not application:
                raise ValueError("Application not found")
            application_id = application["id"]
        else:
            try:
                application_id = int(application_uid)
            except ValueError:
                raise ValueError("Invalid application ID format")

        # Fetch notes
        notes = self.db.query(ApplicationNote).filter(
            ApplicationNote.application_id == application_id,
            ApplicationNote.deleted_at == None
        ).order_by(ApplicationNote.created_at.desc()).all()

        return notes
    

    async def delete_application_note(self, note_id: int, user_id: int):

        note = self.db.query(ApplicationNote).filter_by(id=note_id).first()
        
        if not note:
            raise ValueError("Note not found")
        
        # Check if the note has already been deleted
        if note.deleted_by is not None:
            raise ValueError("Note not found")
        
        note.deleted_at = datetime.now()  
        note.deleted_by = user_id  
        
        self.db.commit()



    async def create_application_disbursement(self, disbursement_data: ApplicationDisbursementDTO):
        """
        Creates a new disbursement record in the database.

        This function receives disbursement data, creates a new `ApplicationDisbursement` object,
        adds it to the database, and returns the created disbursement.

        Args:
            disbursement_data (ApplicationDisbursementDTO): The data for creating the disbursement.

        Returns:
            new_disbursement (ApplicationDisbursement): The created disbursement record.
        
        Raises:
            Exception: If there is any error during the database transaction.
        """

        new_disbursement = ApplicationDisbursement(
            application_id=disbursement_data.application_uid,
            amount=disbursement_data.amount,
            pay_to=disbursement_data.pay_to,
            payment_date=disbursement_data.payment_sent_on,
            policy_uid=disbursement_data.policy_uid,
            endorsement_uid= disbursement_data.endorsement_uid,
            notes=disbursement_data.notes,
            created_by=disbursement_data.user_id,
            created_at=datetime.now(),
        )

        self.db.add(new_disbursement)
        self.db.commit()
        self.db.refresh(new_disbursement)

        return new_disbursement
    
    async def get_application_disbursements(self, application_uid: str):

        """
        Retrieves all disbursements associated with a given application.

        This function checks whether the provided application UID is in string format (e.g., "app_...") or 
        integer format, and retrieves the corresponding application ID. It then queries the database for all 
        non-deleted disbursements associated with the application, ordered by the creation date in descending order.

        Args:
            application_uid (str): The unique identifier of the application (either as a string or an integer).

        Returns:
            list: A list of disbursements associated with the application, excluding any deleted disbursements.

        Raises:
            ValueError: If the application UID is invalid or the application is not found in the database.
        """
        if isinstance(application_uid, str) and application_uid.startswith("app_"):
            application = await self.get(application_uid, with_id=True)
            if not application:
                raise ValueError("Application not found")
            application_id = application["id"]
        else:
            try:
                application_id = int(application_uid)
            except ValueError:
                raise ValueError("Invalid application ID format")

        query = (
            self.db.query(ApplicationDisbursement)
            .outerjoin(Policy, Policy.policy_uid == ApplicationDisbursement.policy_uid)
            .outerjoin(LineOfBusiness, LineOfBusiness.line_of_business_uid == Policy.line_of_business_uid)
            .filter(
                ApplicationDisbursement.application_id == application_id,
                ApplicationDisbursement.deleted_at == None
            )
            .order_by(ApplicationDisbursement.payment_date.desc())
            .add_columns(LineOfBusiness.name.label("coverage_type"))
        )

        results = query.all()

        # Inject `coverage_type` or default to ""
        disbursement_list = []
        for disbursement, coverage_type in results:
            disbursement_data = disbursement.__dict__.copy()
            disbursement_data["coverage_type"] = coverage_type or ""
            disbursement_list.append(disbursement_data)

        return disbursement_list
    

    async def update_application_disbursement(
        self,
        disbursement_id: int,
        disbursement_data: ApplicationDisbursementDTO,
    ) -> ApplicationDisbursement | None:
        """
        Updates an existing application disbursement record in the database.

        This function finds the disbursement by its ID, updates its fields based on the
        provided data, commits the transaction, and returns the updated disbursement.

        Args:
            disbursement_id (int): The ID of the disbursement to update.
            disbursement_data (ApplicationDisbursementDTO): The updated disbursement data.

        Returns:
            ApplicationDisbursement or None: The updated disbursement record if found; otherwise None.
        """
        disbursement = self.db.query(ApplicationDisbursement).filter(
            ApplicationDisbursement.id == disbursement_id
        ).first()

        if not disbursement:
            return None

        # Update fields
        disbursement.application_id = disbursement_data.application_uid
        disbursement.amount = disbursement_data.amount
        disbursement.pay_to = disbursement_data.pay_to
        disbursement.payment_date = disbursement_data.payment_sent_on
        disbursement.policy_uid = disbursement_data.policy_uid
        disbursement.endorsement_uid = disbursement_data.endorsement_uid
        disbursement.notes = disbursement_data.notes
        disbursement.updated_by=disbursement_data.user_id
        disbursement.updated_at=datetime.now()

        self.db.commit()
        self.db.refresh(disbursement)

        return disbursement

    
    async def delete_application_disbursements(self, disbursement_id: int, user_id: int):
        """
        Soft deletes a disbursement by marking it as deleted with a timestamp and the user ID.

        This function checks if the disbursement exists and if it has already been deleted. If it exists and hasn't been 
        deleted, it updates the `deleted_at` timestamp and `deleted_by` fields.

        Args:
            disbursement_id (int): The ID of the disbursement to be deleted.
            user_id (int): The ID of the user who is deleting the disbursement.

        Raises:
            ValueError: If the disbursement is not found or has already been deleted.
        """

        disbursements = self.db.query(ApplicationDisbursement).filter_by(id=disbursement_id).first()
        
        if not disbursements:
            raise ValueError("Disbursement not found")
        
        # check if disbursement have been deleated already
        if disbursements.deleted_by is not None:
            raise ValueError("Disbursement not found")
        
        disbursements.deleted_at = datetime.now()  
        disbursements.deleted_by = user_id  
        
        self.db.commit()

    
    def update_application_details(self, insured_uid: str, insured_info: InsuredDTO):
        """
        Updates the application details for a specific insured individual.
        Args:
            insured_uid (str): The unique identifier of the insured individual.
            insured_info (ApplicationRequestDTO): An object containing the updated 
                application details for the insured individual.
        Returns:
            dict: The response from the insured service after updating the details.
        """
        
        insured_service = InsuredService(self.db, insured_info)

        insured_service_response = insured_service.update(insured_uid)

        return insured_service_response

    async def check_instance(self, application_uid_or_id: str) -> tuple[int, str]:
        """
        Given an application UID or ID, validate it, fetch the application,
        and return (application_id, application_uid).
        Raises ValueError if not found or invalid.
        """
        if isinstance(application_uid_or_id, str) and application_uid_or_id.startswith("app_"):
            application = await self.get(application_uid_or_id, with_id=True)
            if not application:
                raise ValueError("Application not found")
            application_id = application["id"]
        else:
            try:
                application_id = int(application_uid_or_id)
            except ValueError:
                raise ValueError("Invalid application ID format")

        application = self.db.query(Application).filter_by(id=application_id).first()
        if not application:
            raise ValueError("Application not found")

        return application_id, application.application_uid
