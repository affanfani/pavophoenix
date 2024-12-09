from decimal import Decimal
import math
import os

from app.models.application.application_payment import ApplicationPayment
from app.models.agency import Agency
from app.schemas.payment import PaymentRequestDTO

from app.services.application import ApplicationService

from app.utils.exceptions import GeneralException
from app.utils.slack import Slack
from app.utils.epay_api import EPayAPI

from sqlalchemy import text
from sqlalchemy.orm import Session
from datetime import datetime
from dateutil.relativedelta import relativedelta


class PaymentService:
    
    def __init__(self, db: Session, application_uid = None):
        self.db = db
        self.application_uid = application_uid
        self.application = None
        self.headers = None
        self.payment = None
        self.api = EPayAPI()
        self.impersonationKey = None
        self.hack_application_uid = "app_2nw8sH4EMo6Cuh52gKvCEERd7VV"
        self.hack_endorsement_uid = "end_2p83AqPKb2Jor98zPpZ11qboVAy"
        self.hack_quote_number = 7500209
        self.hack_account_number = 6427822

    async def get_payment_information(self, custom_amount):
        
        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.application_uid, with_id=True)
        
        if not self.application:
            return None 

        agency = (
            self.db.query(Agency)
            .filter(
                Agency.agency_uid == self.application["agencyUid"],
            )
            .first()
        )

        calculated_data = await self.calculate_payment_info(custom_amount)
        
        agency_details = {
            "name": agency.name,
            "email": agency.contact.email,
            "address1": agency.business_address.address1,
            "city": agency.business_address.city,
            "state": agency.business_address.state,
            "zip": agency.business_address.zip
        }

        payment_details = {
            "amount": calculated_data["amount"],
            "fees": calculated_data["fees"],
            "total": calculated_data["total"],
            "quotes_info": calculated_data["quotes_info"],
            "amounts_due": calculated_data["amounts_due"],
            "monthly_amount": calculated_data["monthly_amount"],
            "monthly_payment_fees": calculated_data["monthly_payment_fees"], 
            "total_monthly_payment": calculated_data["total_monthly_payment"],
            "number_of_monthly_payments_due": calculated_data["number_of_monthly_payments_due"],
            "number_of_monthly_payments_past_due": calculated_data["number_of_monthly_payments_past_due"],
            "due_date": calculated_data["due_date"],
            "autopay": calculated_data["autopay"]
        }

        """ if self.application["uid"] == self.hack_application_uid:
            payment_details = {
                "amount": amount,
                "fees": fees,
                "total": total,
                "monthly_amount":monthly_payment,
                "monthly_payment_fees": monthly_payment_fees, 
                "total_monthly_payment": total_monthly_payment,
                "end_down_payment_completed": True if endorsement_down_payment else False,
                "number_of_monthly_payments_due": number_of_monthly_payments_due,
                "number_of_monthly_payments_past_due": number_of_monthly_payments_past_due,
                "due_date": due_date,
                "autopay": False
            } """

        return {
            "application_uid": self.application["uid"],
            "policies": self.application['policies'],
            "status": self.application['status'],
            "insured": self.application["insured"],
            "provider": self.application["quotes"][0]["providerShortName"],
            "down_payment_completed": True if calculated_data["down_payment_open"] == 0 else False,
            "set_payments": False,
            "set_payments_completed": False,
            "financing_details": calculated_data["financing_details"],
            "payment_details": payment_details,
            "payment_histories": calculated_data["payment_history"].filter(
                ApplicationPayment.payment_type!="recurring_scheduled"
                                                        ).all(),
            "agency": agency_details,
            "custom_amount": self.application["customAmount"]
        }
        
    
    async def make_payment(self, payment: PaymentRequestDTO):
        
        self.payment = payment
        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.payment.application_uid, with_id=True)

        calculated_data = await self.calculate_payment_info(custom_amount=self.payment.custom_amount, make_payment=True)
        
        token_response = self.create_token()
        if token_response.status_code != 201:
            print(f"Token Error")
            raise GeneralException(status_code=token_response.status_code, detail=token_response.json()["message"])

        token_id = token_response.headers["Location"].split("/")[-1]
        
        validation_response = self.validate_token(token_id)
        if validation_response.status_code != 200:
            raise GeneralException(status_code=validation_response.status_code, detail="Something went wrong with the payment validation")
        
        number_of_monthly_payments_past_due = calculated_data["number_of_monthly_payments_past_due"]

        #monthly_payment_open = total_monthly_payments_due - (total_monthly_payment if total_monthly_payment else 0)
        
        #if monthly_payment_open < 0:
        #    monthly_payment_open = (monthly_payment_count * monthly_payment) + monthly_payment_past_due - monthly_payment 
        
        """ elif self.payment.payment_type == "down_payment":
            if self.application['status'] == "quoteAccepted" and number_of_monthly_payments_past_due > 0:
                amount = down_payment_open + (monthly_payment * number_of_monthly_payments_past_due)
            else:
                amount = down_payment_open
                
        else:
            if self.payment.autopay:
                amount = monthly_payment
            elif total_monthly_payments_past_due > 0:
                if autopay and number_of_monthly_payments_past_due > 1:
                    amount = monthly_payment_past_due - monthly_payment
                else:
                    amount = monthly_payment_past_due
            elif total_monthly_payments_past_due < 0:   
                amount = (monthly_payment_count * monthly_payment + monthly_payment) - total_monthly_payment
            else:
                amount = monthly_payment
         """        
        #if self.application["uid"] == "app_2olDlICmuc4zL0nrMOnCpTGFRmu":
        #    amount = Decimal(5580.09)

        if payment.payment_method == "CC":
            fee = calculated_data["fees"]["creditCardPayerFee"]
        elif payment.payment_method == "ACH":
            fee = calculated_data["fees"]["achPayerFee"]

        headers = self.get_headers()
        schedule_id = None
        transaction_id = None
        
        attribute_values = {
            "paymentType": "installment",
            "accountNumber": self.application["quotes"][0]["quoteNumber"],
            "postalCode": self.application["insured"]["addresses"]["risk"]["zip"],
        }
        
        # Checking payment type and according to that sending payments to epay            
        if self.payment.payment_type == "down_payment" or self.payment.payment_type == "monthly_payment":
            if self.payment.payment_type == "down_payment":
                attribute_values["paymentType"] = "down"
                #if self.application["uid"] == self.hack_application_uid:
                #    attribute_values["accountNumber"] = self.hack_quote_number
                #else:
                attribute_values["accountNumber"] = self.application["quotes"][0]["quoteNumber"]

            if self.payment.payment_type == "monthly_payment":
                attribute_values["paymentType"] = "installment"
                attribute_values["accountNumber"] = calculated_data["application_account_number"] if calculated_data["application_account_number"] else calculated_data["application_quote_number"]
            
            total_amount = calculated_data["amount"] + Decimal(fee)
        
            body_data = {
                "payer": self.application["insured"]["contact"]["name"],
                "amount": float(total_amount),
                "payerFee": fee,
                "emailAddress": self.application["insured"]["contact"]["email"],
                "tokenId": token_id,
                "sendReceipt": True,
                "attributeValues": attribute_values
            }

            if payment.notes:
                body_data["comments"] = payment.notes

            print("Making Payment: ", body_data)
            response = self.api.make_request("POST", "/transactions", body_data, headers=headers)
            if response.status_code == 201:
                transaction_id = response.headers["Location"].split("/")[-1]
            else:
                print(f"Transaction Error")
                print(response.json())
                raise GeneralException(status_code=response.status_code, detail=response.json()["message"])

        elif self.payment.payment_type == "recurring_scheduled":
            attribute_values["paymentType"] = "Installment"
            attribute_values["accountNumber"] = self.application["quotes"][0]["accountNumber"]
            
            body_data = {
                "emailAddress": self.application["insured"]["contact"]["email"],
                "publicTokenId": token_id,
                "attributeValues": attribute_values
            }

            print("Setup Recurring: ", body_data)
            
            #response = self.api.make_request("POST", "/autoPay", body_data, headers=headers)
            #if response.status_code == 201:
            #    # Getting the schedule_id 
            #    schedule_id = response.headers.get("Location").split('/')[-1]
            #else:
            #    print(f"Transaction Error")
            #    print(response.json())
            #    raise GeneralException(status_code=response.status_code, detail=response.json()["message"])
        
        payment_type = self.payment.payment_type.replace("_", " ").title()

        #if response.status_code != 201:
        #    raise GeneralException(status_code=response.status_code, detail=response.json()["message"])
        
        # Push Invoice Receipt
        body_data = {
            "id": int(self.application["quotes"][0]["quoteNumber"]),
            "payer": self.application["insured"]["contact"]["name"],
            "emailAddress": self.application["insured"]["contact"]["email"],
            "paidInvoices": [
                {
                    "id": self.application["quotes"][0]["quoteId"],
                    "paidAmount": float(total_amount),
                    "attributeValues": attribute_values
                }
            ],
            "attributeValues": attribute_values
        }

        if payment.notes:
            body_data["paidInvoices"][0]["comment"] = payment.notes

        print("Invoice Payments: ", body_data)
        #response = self.api.make_request("POST", "/invoices/payments", body_data, headers=headers)
        #if response.status_code != 200:
        #    slack_util = Slack()
        #    slack_message = f"Push Invoice Receipt for transaction_id {transaction_id} Error: {response.json()}"
        #    slack_util.send_message(slack_message, "#phoenix-prod-errors")
        
        # Send Slack Message for received payment
        slack_util = Slack()
        slack_message = f"{payment_type} received for Quote: {self.application["quotes"][0]["uid"]} ({self.application["insured"]["contact"]["name"]})"
        slack_util.send_message(slack_message, "#portal-accepted-quotes")
        
        
        payment_data = {
            "application_id": self.application["id"],
            "quote_uid": self.application["quotes"][0]["uid"],
            "token_id": token_id,
            "payment_type": self.payment.payment_type,
            "schedule_id": schedule_id,
            "transaction_id": transaction_id,
            "payment_method": payment.payment_method.lower(),
            "payment_amount": calculated_data["amount"],
            "fees": fee
        }

        #if self.application["uid"] == self.hack_application_uid:
        #    payment_data["endorsement_uid"] = self.hack_endorsement_uid
        
        # In this scenario we will be taking Custom Payment
        custom_amount = self.payment.custom_amount
        if custom_amount:
            if custom_amount >= calculated_data["down_payment_open"] and self.application['status'] == "quoteAccepted":
                payment_data["payment_amount"] = calculated_data["down_payment_open"]
                self.add_new_payment(payment_data)
                
                custom_amount = Decimal(custom_amount) - calculated_data["down_payment_open"]
                
                # Calculating Monthly Payments paid
                monthly_payments = custom_amount // calculated_data["monthly_amount"]   
            
                remaining_amount = custom_amount - (int(monthly_payments) * calculated_data["monthly_amount"])
                
                for _ in range(int(monthly_payments)):
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = calculated_data["monthly_amount"]
                    self.add_new_payment(payment_data)
                
                if remaining_amount > 0:
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = remaining_amount
                    self.add_new_payment(payment_data)
            elif (
                custom_amount >= calculated_data["monthly_payment_open"] and  
                self.application['status'] in ["pendingApproval", "activated", "latePayment", "intentToCancel"]
            ):  
                payment_data["payment_amount"] = calculated_data["monthly_payment_open"]
                if calculated_data["monthly_payment_open"] > 0:
                    self.add_new_payment(payment_data)
                
                custom_amount = Decimal(custom_amount) - calculated_data["monthly_payment_open"]
                
                monthly_payments = custom_amount // calculated_data["monthly_amount"]   
                
                remaining_amount = custom_amount - (int(monthly_payments) * calculated_data["monthly_amount"]) 

                for _ in range(int(monthly_payments)):
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = calculated_data["monthly_amount"] 
                    self.add_new_payment(payment_data)
                    
                if remaining_amount > 0:
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = remaining_amount
                    self.add_new_payment(payment_data)
            else:
                if self.application['status'] == "quoteAccepted":
                    payment_data["payment_type"] = "down_payment"
                else:
                    payment_data["payment_type"] = "monthly_payment"
                payment_data["payment_amount"] = custom_amount
                self.add_new_payment(payment_data)
    
        #elif self.application["uid"] == "app_2olDlICmuc4zL0nrMOnCpTGFRmu":
        #    payment_data["payment_amount"] = 5580.09
        #    payment_data["payment_type"] = "down_payment"
        #    self.add_new_payment(payment_data)
        # In this scenario we will be taking Down Payment + monthly     
        elif self.application['status'] == "quoteAccepted" and number_of_monthly_payments_past_due > 0:
            # Creating Payment history for down Payment 
            payment_data["payment_amount"] = calculated_data["down_payment_open"]
            self.add_new_payment(payment_data)
            
            # Creating Payment history for the Monthly Installment
            payment_data["payment_amount"] = calculated_data["monthly_amount"]
            payment_data["payment_type"] = "monthly_payment"
            
            for _ in range(number_of_monthly_payments_past_due):
                self.add_new_payment(payment_data)
        else:
            if self.payment.payment_type == "down_payment":
                payment_data["payment_amount"] = calculated_data["down_payment_open"]
                payment_data["payment_type"] = "down_payment"
                self.add_new_payment(payment_data)

            elif self.payment.payment_type == "monthly_payment" and number_of_monthly_payments_past_due > 0:
                # Check if first Monthly installment should be for the full amount
                if number_of_monthly_payments_past_due > 1:
                    if not calculated_data["amount"] == number_of_monthly_payments_past_due * calculated_data["monthly_amount"]:
                        left_over_amount = calculated_data["amount"] - ((number_of_monthly_payments_past_due - 1) * calculated_data["monthly_amount"])

                        # This check will only work for autopay payments
                        if calculated_data["autopay"] and left_over_amount <= 0:
                           left_over_amount = calculated_data["monthly_amount"] + left_over_amount
                           number_of_monthly_payments_past_due = number_of_monthly_payments_past_due - 1
        
                        payment_data["payment_amount"] = left_over_amount
                        self.add_new_payment(payment_data)
                    else:
                        payment_data["payment_amount"] = calculated_data["monthly_amount"]
                        self.add_new_payment(payment_data)
                else:
                    if not calculated_data["amount"] == calculated_data["monthly_amount"]:
                        payment_data["payment_amount"] = calculated_data["amount"]
                        self.add_new_payment(payment_data)
                
                # Creating Payment history for the Monthly Installment
                payment_data["payment_amount"] = calculated_data["monthly_amount"]
                payment_data["payment_type"] = "monthly_payment"
                
                for _ in range(number_of_monthly_payments_past_due - 1):
                    self.add_new_payment(payment_data)
            else:
                self.add_new_payment(payment_data)

        if self.payment.payment_type == "down_payment":
            # get the sum of all application payments where type is down_payemnt
            total_down_payment = (
                self.db.query(ApplicationPayment)
                .filter(
                    ApplicationPayment.application_id == self.application["id"],
                    ApplicationPayment.payment_type == "down_payment"
                )
                .with_entities(text("SUM(payment_amount)"))
                .scalar()
            )
            if total_down_payment == self.application["quotes"][0]["quoteTerms"]["dueAtSigning"] and self.application["status"] == "quoteAccepted":
                application_service = ApplicationService(self.db)
                await application_service.update_status(self.application["id"], "pendingApproval")
        
        return True


    def create_token(self):
        body_data = {
            "payer": self.application["insured"]["contact"]["name"],
            "emailAddress": self.application["insured"]["contact"]["email"],
            "attributeValues": {}
        }

        # According to payment type send body data attributeValues
        #if self.application["uid"] == self.hack_application_uid:
        #    if self.payment.payment_type == "down_payment":
        #        body_data["attributeValues"]["AccountNumber"] = self.hack_quote_number
        #    else:
        #        body_data["attributeValues"]["AccountNumber"] = self.hack_account_number
        #else:
        if self.payment.payment_type == "down_payment":
            body_data["attributeValues"]["AccountNumber"] = self.application["quotes"][0]["quoteNumber"]
        elif self.payment.payment_type == "monthly_payment" and self.application['status'] == "pendingApproval":
            body_data["attributeValues"]["AccountNumber"] = self.application["quotes"][0]["quoteNumber"]
        else:
            body_data["attributeValues"]["AccountNumber"] = self.application["quotes"][0]["accountNumber"]

        if self.payment.payment_method == "ACH":
            body_data["bankAccountInformation"] = {
                "accountHolder": self.payment.bank_account.account_holder,
                "accountNumber": self.payment.bank_account.account_number,
                "routingNumber": self.payment.bank_account.routing_number,
                "accountType": self.payment.bank_account.account_type
            }
        elif self.payment.payment_method == "CC":
            body_data["creditCardInformation"] = {
                "accountHolder": self.payment.credit_card.account_holder,
                "cardNumber": self.payment.credit_card.card_number,
                "cvc": self.payment.credit_card.cvc,
                "month": self.payment.credit_card.expiration_month,
                "year": self.payment.credit_card.expiration_year,
                "postalCode": self.payment.credit_card.zip_code
            }
        
        headers = self.get_headers()
        response = self.api.make_request("POST", "/tokens", body_data, headers)
        
        return response
    
    def validate_token(self, token_id):
        headers = self.get_headers()
        
        response = self.api.make_request("GET", f"/tokens/{token_id}", headers=headers)
        return response

    async def get_transaction_fees(self, provider_short_name, amount):
        headers = self.get_headers()
        
        url = f"/transactionFees?amount={amount}"
        if provider_short_name == "capital":
            #if self.application["uid"] == self.hack_application_uid:
            #    account_number = self.hack_quote_number
            #else:
            account_number = self.application["quotes"][0]["quoteNumber"]
            
            postal_code = self.application["insured"]["addresses"]["risk"]["zip"]
            url += f"&paymentType=down&accountNumber={account_number}&postalCode={postal_code}"

        response = self.api.make_request("GET", endpoint=url, headers=headers)
        return response.json()
    
    def get_headers(self):
        headers = None
        
        if self.impersonationKey is None:
            key = "EPAY_" + self.application["quotes"][0]["providerShortName"].upper() + "_KEY"
            self.impersonationKey = os.environ.get(key)
            
        if not self.impersonationKey is None:
            headers = {
                "impersonationAccountKey": self.impersonationKey
            }
        
        return headers
    
    def calculate_months_payment_due(self, first_payment_due):
        today = datetime.today().date()
        effective_date = first_payment_due - relativedelta(months=1)
        
        # Calculate the difference
        delta = relativedelta(today, effective_date)
        months_passed = delta.years * 12 + delta.months
        
        return months_passed
    
    def calculate_months_payment_past_due(self, total_payments_due, monthly_payment, total_payments_made):
        total_amount_due = total_payments_due * monthly_payment
        total_amount_left = total_amount_due - (total_payments_made if total_payments_made else 0)
        total_number_of_payments_left = total_amount_left / monthly_payment
        
        return math.ceil(total_number_of_payments_left)
        
    def add_new_payment(self, payment_data):
        new_payment = ApplicationPayment(**payment_data)
        self.db.add(new_payment)
        self.db.commit()

    async def calculate_payment_info(self, make_payment=False, custom_amount=None):
        
           
        
        payment_history = (
            self.db.query(ApplicationPayment)
            .filter(
                ApplicationPayment.application_id == self.application["id"],
                    )
            .order_by(ApplicationPayment.created_at.asc())
            
        )

        endorsement_down_payment = payment_history.filter(
            ApplicationPayment.endorsement_uid.isnot(None),
            ApplicationPayment.application_id == self.application["id"],
            ApplicationPayment.payment_type == "down_payment"
        ).first()

        down_payment = Decimal(0.0)
        amount_financed = Decimal(0.0)
        monthly_payment = Decimal(0.0)
        number_of_payments = 0
        pfa = None
        
        application_quote_number = None
        application_account_number = None

        for quote in self.application["quotes"]:
            if hasattr(quote, "endorsementUid"):
                if endorsement_down_payment:
                    down_payment += quote["quoteTerms"]["dueAtSigning"]
                    amount_financed += quote["quoteTerms"]["amountFinanced"]
                    monthly_payment += quote["quoteTerms"]["paymentAmount"]
            else:
                application_quote_number = quote["quoteNumber"]
                if hasattr(quote, "accountNumber"):
                    application_account_number = quote["accountNumber"]
                down_payment += quote["quoteTerms"]["dueAtSigning"]
                amount_financed += quote["quoteTerms"]["amountFinanced"]
                monthly_payment += quote["quoteTerms"]["paymentAmount"]
                pfa = quote["agreements"]["unsigned"]["url"]
                number_of_payments = quote["quoteTerms"]["numberOfPayments"]

        

        financing_details = {
            "down_payment": down_payment,
            "amount_financed": amount_financed,
            "number_of_payments": number_of_payments,
            "monthly_payment": monthly_payment,
            "pfa": pfa
        }

        # sum all payments with payment type down_payment
        total_down_payment = (
            payment_history
            .filter(
                ApplicationPayment.payment_type == "down_payment"
            )
            .with_entities(text("SUM(payment_amount)"))
            .scalar()
        )
        down_payment_open = down_payment - (total_down_payment if total_down_payment else 0)
        
        # sum all payments with payment type monthly_payment
        total_monthly_payment = (
            payment_history
            .filter(
                ApplicationPayment.payment_type == "monthly_payment"
            )
            .with_entities(text("SUM(payment_amount)"))
            .scalar()
        )

        first_payment_due = None
        amounts_due = []
        total_down_payments = total_down_payment if total_down_payment else 0
        total_monthly_payments = total_monthly_payment if total_monthly_payment else 0
        
        quotes_info = []
        for quote in self.application["quotes"]:
            print("QUOTE: ", quote)
            
            #if not hasattr(quote, "endorsementUid"):
            first_payment_due = datetime.strptime(quote["quoteTerms"]["firstPaymentDue"], "%Y-%m-%d").date()

            print("Quote: ", quote["uid"])
            quote_dp_payments = payment_history.filter(
                ApplicationPayment.payment_type == "down_payment",
                ApplicationPayment.quote_uid == quote["uid"]
            ).with_entities(text("SUM(payment_amount)")).scalar()

            quote_dp_payments = quote_dp_payments if quote_dp_payments else 0

            total_amount_dp_due = quote["quoteTerms"]["dueAtSigning"] - quote_dp_payments

            if total_amount_dp_due > 0:
                if not any(d["due_date"] == "past_due" for d in amounts_due):
                    amounts_due.append({
                        "due_date": "past_due",
                        "amount": total_amount_dp_due
                    })
                else:
                    for item in amounts_due:
                        if item["due_date"] == "past_due":
                            item["amount"] += total_amount_dp_due

            quote_monthly_payments = payment_history.filter(
                ApplicationPayment.payment_type == "monthly_payment",
                ApplicationPayment.quote_uid == quote["uid"]
            ).with_entities(text("SUM(payment_amount)")).scalar()

            quote_monthly_payments = quote_monthly_payments if quote_monthly_payments else 0

            if quote_monthly_payments == 0 or quote_monthly_payments is None:
                monthly_payment_count = 0
                monthly_payment_remainder = 0
            else:
                # Calculate the number of monthly payments made
                monthly_payment_count = quote_monthly_payments // quote["quoteTerms"]["paymentAmount"]
                # Save the remainder of the division
                monthly_payment_remainder = quote_monthly_payments % quote["quoteTerms"]["paymentAmount"]

            if monthly_payment_count < quote["quoteTerms"]["numberOfPayments"] and monthly_payment_count != 0:
                next_due_date = first_payment_due + relativedelta(months=monthly_payment_count)
                next_due_date = next_due_date.strftime("%m/%d/%Y") 
            elif monthly_payment_count == quote["quoteTerms"]["numberOfPayments"]:
                next_due_date = None
            else:
                next_due_date = first_payment_due.strftime("%m/%d/%Y")

            print("Next Due Date: ", next_due_date)

            number_of_monthly_payments_due = self.calculate_months_payment_due(first_payment_due)
            number_of_monthly_payments_past_due = self.calculate_months_payment_past_due(number_of_monthly_payments_due, quote["quoteTerms"]["paymentAmount"], quote_monthly_payments)
            
            total_amount_monthly_payments_past_due = number_of_monthly_payments_past_due * quote["quoteTerms"]["paymentAmount"]
            total_amount_monthly_payments_due = (number_of_monthly_payments_due - number_of_monthly_payments_past_due) * quote["quoteTerms"]["paymentAmount"]
            
            if total_amount_monthly_payments_past_due > 0:
                if not any(d["due_date"] == "past_due" for d in amounts_due):
                    amounts_due.append({
                        "due_date": "past_due",
                        "amount": total_amount_monthly_payments_past_due
                    })
                else:
                    for item in amounts_due:
                        if item["due_date"] == "past_due":
                            item["amount"] += total_amount_monthly_payments_past_due

            
            
            quote_info = {
                "quoteUid": quote["uid"],
                "quoteNumber": quote["quoteNumber"],
                "accountNumber": quote["accountNumber"] if hasattr(quote, "accountNumber") else None,
                "providerShortName": quote["providerShortName"],
                "downPayment": quote["quoteTerms"]["dueAtSigning"],
                "downPaymentAmountDue": total_amount_dp_due,
                "monthlyPayment": quote["quoteTerms"]["paymentAmount"],
                "monthlyPaymentAmountPastDue": total_amount_monthly_payments_past_due,
                "agreements": quote["agreements"]
            }

            print("Quote Info: ", quote_info)
            quotes_info.append(quote_info)     

        due_date = first_payment_due.strftime("%m/%d/%Y")
        

        if total_monthly_payment == 0 or total_monthly_payment is None:
            monthly_payment_count = 0
        else:
            monthly_payment_count = total_monthly_payment // monthly_payment

        autopay = True if payment_history.filter(ApplicationPayment.payment_type == 'recurring_scheduled').first() else False
        
        
        number_of_payments = self.application["quotes"][0]["quoteTerms"]['numberOfPayments']
        amount = 0
        number_of_monthly_payments_due = self.calculate_months_payment_due(first_payment_due)
        number_of_monthly_payments_past_due = self.calculate_months_payment_past_due(number_of_monthly_payments_due, monthly_payment, total_monthly_payment)
        total_monthly_payments_due = number_of_monthly_payments_due * monthly_payment
        total_monthly_payments_past_due = number_of_monthly_payments_past_due * monthly_payment
        monthly_payment_past_due = total_monthly_payments_due - (total_monthly_payment if total_monthly_payment else 0)
        
        if self.application['status'] == "quoteAccepted" and number_of_monthly_payments_due > 0:
            amount = down_payment_open + (monthly_payment * number_of_monthly_payments_due)

        elif self.application['status'] == "quoteAccepted":
            amount = down_payment_open + monthly_payment_past_due
        elif self.application['status'] in ["activated", "latePayment", "intentToCancel"]:
            if total_monthly_payments_past_due > 0:
                if autopay and number_of_monthly_payments_past_due > 1:
                    amount = monthly_payment_past_due - monthly_payment
                else:
                    amount = monthly_payment_past_due
            elif total_monthly_payments_past_due < 0:
                amount = (monthly_payment_count * monthly_payment + monthly_payment) - total_monthly_payment
            else:
                amount = monthly_payment
        elif self.application['status'] == "pendingApproval" and number_of_monthly_payments_past_due > 0:
            amount = monthly_payment_past_due

        if monthly_payment_count < number_of_payments and monthly_payment_count != 0:
            due_date = first_payment_due + relativedelta(months=monthly_payment_count)
            due_date = due_date.strftime("%m/%d/%Y") 
        
        elif monthly_payment_count == number_of_payments:
            due_date = None

        if down_payment_open > 0:
            amount = down_payment_open

        if make_payment and custom_amount is not None:
            amount = Decimal(custom_amount)
        
        fees = await self.get_transaction_fees(self.application["quotes"][0]["providerShortName"], amount)
        monthly_payment_fees = await self.get_transaction_fees(self.application["quotes"][0]["providerShortName"], monthly_payment)

        total = {
            "cc": Decimal(amount) + Decimal(fees["creditCardPayerFee"]),
            "ach": Decimal(amount) + Decimal(fees["achPayerFee"])
        }
        total_monthly_payment = {
            "cc": Decimal(monthly_payment) + Decimal(monthly_payment_fees["creditCardPayerFee"]),
            "ach": Decimal(monthly_payment) + Decimal(monthly_payment_fees["achPayerFee"])
        }

        payment_info = {
            "amount": amount,
            "fees": fees,
            "total": total,
            "quotes_info": quotes_info,
            "amounts_due": amounts_due,
            "down_payment_open": down_payment_open,
            "monthly_amount":monthly_payment,
            "monthly_payment_fees": monthly_payment_fees, 
            "total_monthly_payment": total_monthly_payment,
            "number_of_monthly_payments_due": number_of_monthly_payments_due,
            "number_of_monthly_payments_past_due": number_of_monthly_payments_past_due,
            "financing_details": financing_details,
            "application_quote_number": application_quote_number,
            "application_account_number": application_account_number,
            "payment_history": payment_history,
            "due_date": due_date,
            "autopay": autopay
        }

        return payment_info