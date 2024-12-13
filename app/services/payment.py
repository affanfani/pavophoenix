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
from datetime import datetime, date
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
        self.calculated_data = None
    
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
        self.calculated_data = calculated_data
        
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
            "autopay": calculated_data["autopay"]
        }

        return {
            "application_uid": self.application["uid"],
            "policies": self.application['policies'],
            "status": self.application['status'],
            "insured": self.application["insured"],
            "provider": self.application["quotes"][0]["providerShortName"],
            "set_payments": False,
            "set_payments_completed": False,
            "financing_details": calculated_data["financing_details"],
            "payment_details": payment_details,
            "payment_histories": calculated_data["payment_history"].filter(
                ApplicationPayment.payment_type!="recurring_scheduled").all(),
            "agency": agency_details,
            "custom_amount": self.application["customAmount"]
        }
        
    
    async def make_payment(self, payment: PaymentRequestDTO):
        
        self.payment = payment
        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.payment.application_uid, with_id=True)

        calculated_data = await self.calculate_payment_info(custom_amount=self.payment.custom_amount, make_payment=True)
        self.calculated_data = calculated_data

        token_response = self.create_token()
        if token_response.status_code != 201:
            print(f"Token Error")
            raise GeneralException(status_code=token_response.status_code, detail=token_response.json()["message"])

        token_id = token_response.headers["Location"].split("/")[-1]
        
        validation_response = self.validate_token(token_id)
        if validation_response.status_code != 200:
            raise GeneralException(status_code=validation_response.status_code, detail="Something went wrong with the payment validation")
        
        calculated_amounts = self.calculate_amounts(self.payment.payment_type, payment.payment_method)
        print("Calculated Amounts: ", calculated_amounts)
        amount = calculated_amounts["amount"]
        fee = calculated_amounts["fee"]
        total_amount = float(amount) + float(fee)
        
        headers = self.get_headers()
        schedule_id = None
        transaction_id = None
        
        attribute_values = {
            "paymentType": "installment",
            "accountNumber": calculated_data["application_quote_number"],
            "postalCode": self.application["insured"]["addresses"]["risk"]["zip"],
        }
        
        payment_data = {
            "application_id": self.application["id"],
            "quote_uid": self.application["quotes"][0]["uid"],
            "token_id": token_id,
            "payment_type": self.payment.payment_type,
            "schedule_id": schedule_id,
            "transaction_id": transaction_id,
            "payment_method": payment.payment_method.lower(),
            "payment_amount": amount,
            "fees": fee
        }
        
        # Checking payment type and according to that sending payments to epay            
        print("Payment Type: ", self.payment.payment_type)
        if self.payment.payment_type != "recurring_scheduled":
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
            
            if self.payment.payment_type == "total_payment" or self.payment.payment_type == "custom_payment":
                # check if there is a down payment open
                paid_amount = amount
                break_loop = False
                for quote_info in calculated_data["quotes_info"]:
                    print("Quote ID: ", quote_info["quoteUid"])
                    print("Down Payment Open: ", quote_info["downPaymentOpen"])
                    if quote_info["downPaymentOpen"] > 0:
                        print("Paid Amount: ", paid_amount)
                        attribute_values["accountNumber"] = quote_info["quoteUid"]
                        payment_data["quote_uid"] = quote_info["quoteUid"]
                        if quote_info["downPaymentOpen"] >= paid_amount:
                            amount_used = paid_amount
                            break_loop = True
                        else:
                            amount_used = quote_info["downPaymentOpen"]
                            
                        fees = await self.get_transaction_fees(self.application["quotes"][0]["providerShortName"], amount_used)
                        fee = float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                        new_total_amount = float(amount_used) + fee
                        body_data["amount"] = float(new_total_amount)
                        body_data["payerFee"] = fee
                        
                        paid_amount -= float(amount_used)
                        
                        body_data["attributeValues"] = attribute_values
                        print("push payment: ", body_data)
                        self.push_payment(body_data, headers)
                        
                        payment_data["payment_type"] = "down_payment"
                        payment_data["payment_amount"] = amount_used
                        payment_data["fees"] = fee
                        print("Add payment: ", payment_data)
                        self.add_new_payment(payment_data)

                    if break_loop:
                        break

                # if there is still an amount to pay, then it is a payment towards the monthly payments
                if paid_amount > 0:
                    attribute_values["paymentType"] = "installment"
                    attribute_values["accountNumber"] = calculated_data["application_account_number"]

                    body_data["attributeValues"] = attribute_values
                    fees = await self.get_transaction_fees(self.application["quotes"][0]["providerShortName"], paid_amount)
                    fee = float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])

                    body_data["amount"] = float(paid_amount) + fee
                    body_data["payerFee"] = fee
                    self.push_payment(body_data, headers)

                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = paid_amount
                    payment_data["fees"] = fee
                    self.add_new_payment(payment_data)

            
            elif self.payment.payment_type == "down_payment":
                print("Down Payment: ", amount)
                attribute_values["paymentType"] = "down"

                paid_amount = amount
                break_loop = False
                for quote_info in calculated_data["quotes_info"]:
                    print("Quote ID: ", quote_info["quoteUid"])
                    print("Down Payment Open: ", quote_info["downPaymentOpen"])
                    if quote_info["downPaymentOpen"] > 0:
                        print("Paid Amount: ", paid_amount)
                        if quote_info["downPaymentOpen"] >= paid_amount:
                            attribute_values["accountNumber"] = quote_info["quoteUid"]
                            payment_data["quote_uid"] = quote_info["quoteUid"]
                            break_loop = True
                        else:
                            fees = await self.get_transaction_fees(self.application["quotes"][0]["providerShortName"], quote_info["downPaymentOpen"])
                            new_total_amount = float(quote_info["downPaymentOpen"]) + float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                            body_data["amount"] = float(new_total_amount)
                            body_data["payerFee"] = fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"]
                            paid_amount -= float(quote_info["downPaymentOpen"])
                        
                        body_data["attributeValues"] = attribute_values
                        print("push payment: ", body_data)
                        self.push_payment(body_data, headers)
                        
                        payment_data["payment_type"] = "down_payment"
                        print("Add payment: ", payment_data)
                        self.add_new_payment(payment_data)

                    if break_loop:
                        break
            
            elif self.payment.payment_type == "monthly_payment" or self.payment.payment_type == "monthly_late_payment":
                print("Monthly Payment: ", amount)
                attribute_values["paymentType"] = "installment"
                attribute_values["accountNumber"] = calculated_data["application_account_number"]

                body_data["attributeValues"] = attribute_values
                self.push_payment(body_data, headers)

                payment_data["payment_type"] = "monthly_payment"
                self.add_new_payment(payment_data)

            elif self.payment.payment_type == "monthly_down_payment":
                # get monthly amount from amounts_due where type is monthly_payment
                monthly_payment_paid = next((d["amount"] for d in calculated_data["amounts_due"] if d["type"] == "monthly_payment"), None)
                monthly_payment_fees = next((d["fees"] for d in calculated_data["amounts_due"] if d["type"] == "monthly_payment"), None)
                down_payment_paid = next((d["amount"] for d in calculated_data["amounts_due"] if d["type"] == "down_payment"), None)
                down_payment_fees = next((d["fees"] for d in calculated_data["amounts_due"] if d["type"] == "down_payment"), None)
                
                paid_amount = down_payment_paid
                break_loop = False
                for quote_info in calculated_data["quotes_info"]:
                    print("Quote ID: ", quote_info["quoteUid"])
                    print("Down Payment Open: ", quote_info["downPaymentOpen"])
                    if quote_info["downPaymentOpen"] > 0:
                        print("Paid Amount: ", paid_amount)
                        if quote_info["downPaymentOpen"] >= paid_amount:
                            fee = float(down_payment_fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                            
                            attribute_values["accountNumber"] = quote_info["quoteUid"]
                            body_data["payerFee"] = fee
                            body_data["amount"] = float(quote_info["downPaymentOpen"]) + fee

                            payment_data["quote_uid"] = quote_info["quoteUid"]
                            payment_data["fees"] = fee
                            payment_data["payment_amount"] = quote_info["downPaymentOpen"]
                            
                            break_loop = True
                        else:
                            fees = await self.get_transaction_fees(self.application["quotes"][0]["providerShortName"], quote_info["downPaymentOpen"])
                            new_total_amount = float(quote_info["downPaymentOpen"]) + float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                            body_data["amount"] = float(new_total_amount)
                            body_data["payerFee"] = fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"]
                            paid_amount -= float(quote_info["downPaymentOpen"])
                        
                        body_data["attributeValues"] = attribute_values
                        print("push payment: ", body_data)
                        self.push_payment(body_data, headers)
                        
                        payment_data["payment_type"] = "down_payment"
                        print("Add payment: ", payment_data)
                        self.add_new_payment(payment_data)

                    if break_loop:
                        break

                print("Monthly Payment: ", monthly_payment_paid)
                fee = float(monthly_payment_fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                
                attribute_values["paymentType"] = "installment"
                attribute_values["accountNumber"] = calculated_data["application_account_number"]

                body_data["attributeValues"] = attribute_values
                body_data["payerFee"] = fee
                body_data["amount"] = float(monthly_payment_paid) + fee
                self.push_payment(body_data, headers)

                payment_data["payment_type"] = "monthly_payment"
                payment_data["payment_amount"] = monthly_payment_paid
                payment_data["fees"] = fee
                self.add_new_payment(payment_data)

            
            
            
            # Push Invoice Receipt
            """ body_data = {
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

            response = self.api.make_request("POST", "/invoices/payments", body_data, headers=headers)
            if response.status_code != 200:
                slack_util = Slack()
                slack_message = f"Push Invoice Receipt for transaction_id {transaction_id} Error: {response.json()}"
                slack_util.send_message(slack_message, "#phoenix-prod-errors") """

        elif self.payment.payment_type == "recurring_scheduled":
            attribute_values["paymentType"] = "Installment"
            attribute_values["accountNumber"] = calculated_data["application_account_number"]
            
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
            "payment_amount": amount,
            "fees": fee
        }

        #if self.application["uid"] == self.hack_application_uid:
        #    payment_data["endorsement_uid"] = self.hack_endorsement_uid
        
        if self.payment.payment_type == "down_payment" or self.payment.payment_type == "monthly_down_payment":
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
        effective_date = first_payment_due - relativedelta(months=1) + relativedelta(days=1)

        print("Today: ", today)
        print("Effective Date: ", effective_date)
        
        # Calculate the difference
        delta = relativedelta(today, effective_date)
        months_passed = delta.years * 12 + delta.months

        print("Months Passed: ", months_passed)
        
        return months_passed
    
    def calculate_months_payment_past_due(self, total_payments_due, monthly_payment, total_payments_made):
        print("Total Payments Due: ", total_payments_due)
        print("Monthly Payment: ", monthly_payment)
        print("Total Payments Made: ", total_payments_made)
        total_amount_due = total_payments_due * monthly_payment
        print("Total Amount Due: ", total_amount_due)
        total_amount_left = total_amount_due - (total_payments_made if total_payments_made else 0)
        total_amount_left = total_amount_left if total_amount_left > 0 else 0
        print("Total Amount Left: ", total_amount_left)
        total_number_of_payments_left = 0 if total_amount_left == 0 else total_amount_left / monthly_payment
        print("Total Number of Payments Left: ", total_number_of_payments_left)
        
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
            .order_by(ApplicationPayment.created_at.desc())
            
        )

        application_quote_number = None
        application_account_number = None
        amounts_due = []

        total_monthly_payment = (
            payment_history
            .filter(
                ApplicationPayment.payment_type == "monthly_payment"
            )
            .with_entities(text("SUM(payment_amount)"))
            .scalar()
        )
        total_monthly_payments = total_monthly_payment if total_monthly_payment else 0
        
        quotes_info = []
        for quote in self.application["quotes"]:
            print("QUOTE: ", quote)

            down_payment = float(0.0)
            amount_financed = float(0.0)
            monthly_payment = float(0.0)
            number_of_payments = 0
            pfa = None

            if "endorsementUid" in quote:
                down_payment = quote["quoteTerms"]["dueAtSigning"]
            else:
                down_payment = quote["quoteTerms"]["dueAtSigning"]
                
                application_quote_number = quote["quoteNumber"]
                if "accountNumber" in quote:
                    application_account_number = quote["accountNumber"]             

            print("Down Payment: ", down_payment)
                
            amount_financed = quote["quoteTerms"]["amountFinanced"]
            monthly_payment = quote["quoteTerms"]["paymentAmount"]
            number_of_payments = quote["quoteTerms"]["numberOfPayments"]
            
            pfa = quote["agreements"]["unsigned"]["url"]   
            first_payment_due = datetime.strptime(quote["quoteTerms"]["firstPaymentDue"], "%Y-%m-%d").date()

            # sum all payments with payment type down_payment
            total_down_payment = (
                payment_history
                .filter(
                    ApplicationPayment.payment_type == "down_payment",
                    ApplicationPayment.quote_uid == quote["uid"]
                )
                .with_entities(text("SUM(payment_amount)"))
                .scalar()
            )
            total_down_payments = total_down_payment if total_down_payment else 0
            down_payment_open = down_payment - (total_down_payment if total_down_payment else 0)

            print("Total Down Payment: ", total_down_payments)
            print("Down Payment Open: ", down_payment_open)
            
            total_amount_dp_due = quote["quoteTerms"]["dueAtSigning"] - total_down_payments

            if total_amount_dp_due > 0:
                if not any(d["type"] == "down_payment" for d in amounts_due):
                    amounts_due.append({
                        "due_date": "due_now",
                        "type": "down_payment",
                        "amount": total_amount_dp_due,
                    })
                else:
                    for item in amounts_due:
                        if item["type"] == "down_payment":
                            item["amount"] += total_amount_dp_due

            # sum all payments with payment type monthly_payment
            if (("endorsementUid" in quote) and quote["status"] == "activated") or ("endorsementUid" not in quote):
                if total_monthly_payments == 0 or total_monthly_payments is None:
                    monthly_payment_count = 0
                    monthly_payment_remainder = 0
                else:
                    # Calculate the number of monthly payments made
                    monthly_payment_count = total_monthly_payments // quote["quoteTerms"]["paymentAmount"]
                    # Save the remainder of the division
                    monthly_payment_remainder = total_monthly_payments % quote["quoteTerms"]["paymentAmount"]

                print("Monthly payment count: ", monthly_payment_count)

                number_of_monthly_payments_due = self.calculate_months_payment_due(first_payment_due)
                number_of_monthly_payments_past_due = self.calculate_months_payment_past_due(number_of_monthly_payments_due, quote["quoteTerms"]["paymentAmount"], total_monthly_payments)
                
                print("Number of Monthly Payments Due: ", number_of_monthly_payments_due)
                print("Number of Monthly Payments Past Due: ", number_of_monthly_payments_past_due)
                
                #if monthly_payment_count > number_of_monthly_payments_due:
                #    next_due_date = first_payment_due + relativedelta(months=monthly_payment_count)
                #else:
                next_due_date = first_payment_due + relativedelta(months=number_of_monthly_payments_due)
                
                total_amount_monthly_payments_past_due = number_of_monthly_payments_past_due * quote["quoteTerms"]["paymentAmount"]
                total_amount_monthly_payments_due = (number_of_monthly_payments_due - number_of_monthly_payments_past_due) * quote["quoteTerms"]["paymentAmount"]
                
                print("Total Amount Monthly Payments Past Due: ", total_amount_monthly_payments_past_due)
                print("Total Amount Monthly Payments Due: ", total_amount_monthly_payments_due)
                
                if total_amount_monthly_payments_past_due > 0:
                    if not any(d["due_date"] == "past_due" for d in amounts_due):
                        amounts_due.append({
                            "due_date": "past_due",
                            "type": "late_payment",
                            "amount": total_amount_monthly_payments_past_due
                        })
                    else:
                        for item in amounts_due:
                            if item["due_date"] == "past_due":
                                item["amount"] += total_amount_monthly_payments_past_due   

                if not any(d["due_date"] == next_due_date for d in amounts_due):
                    amounts_due.append({
                        "due_date": next_due_date,
                        "type": "monthly_payment",
                        "amount": monthly_payment
                    })
                else:
                    for item in amounts_due:
                        if item["due_date"] == next_due_date:
                            item["amount"] += monthly_payment

                total_monthly_payments -= total_amount_monthly_payments_due

                print("Total Monthly Payments NEW: ", total_monthly_payments)
            
            quote_info = {
                "quoteUid": quote["uid"],
                "quoteNumber": quote["quoteNumber"],
                "accountNumber": quote["accountNumber"] if hasattr(quote, "accountNumber") else None,
                "providerShortName": quote["providerShortName"],
                "downPayment": quote["quoteTerms"]["dueAtSigning"],
                "downPaymentOpen": down_payment_open,
                "monthlyPayment": quote["quoteTerms"]["paymentAmount"] if (("endorsementUid" in quote) and quote["status"] == "activated") or ("endorsementUid" not in quote) else 0,
                "monthlyPaymentPastDue": total_amount_monthly_payments_past_due,
                "next_due_date": next_due_date,
                "agreements": quote["agreements"]
            }

            down_payment_open = 0
            total_amount_monthly_payments_past_due = 0

            print("Quote Info: ", quote_info)
            quotes_info.append(quote_info)     

        print("Extra monthly paid amount: ", total_monthly_payments)
        next_monthly_payment = sum(quote_info["monthlyPayment"] for quote_info in quotes_info)
        print("Next Monthly Payment: ", next_monthly_payment)
        while total_monthly_payments > 0:
            
            if total_monthly_payments >= next_monthly_payment:
                # add a month to the due date for monthly_payment in amounts_due
                for amount in amounts_due:
                    if amount["type"] == "monthly_payment":
                        if isinstance(amount["due_date"], str):
                            # Parse the string to a datetime object
                            current_due_date = datetime.strptime(amount["due_date"], "%Y-%m-%d").date()
                            # Add one month
                            new_due_date = current_due_date + relativedelta(months=1)
                            # Update the due_date in the dictionary
                            amount["due_date"] = new_due_date.strftime("%Y-%m-%d")
                        elif isinstance(amount["due_date"], date):
                            # If due_date is already a datetime object
                            new_due_date = amount["due_date"] + relativedelta(months=1)
                            amount["due_date"] = new_due_date.strftime("%Y-%m-%d")
                        else:
                            # Handle unexpected data types
                            print(f"Unexpected due_date format: {amount['due_date']}")

                for quote_info in quotes_info:
                    due_date = quote_info["next_due_date"]
                    if isinstance(due_date, date):
                        # If due_date is a datetime.date object
                        new_due_date = due_date + relativedelta(months=1)
                        quote_info["next_due_date"] = new_due_date.strftime("%Y-%m-%d")
                    else:
                        # Handle unexpected data types
                        print(f"Unexpected due_date format: {quote_info["next_due_date"]}")
                
                total_monthly_payments -= next_monthly_payment
            
            else:
                # check if the amount is equal to a monthlyPayment in quotes_info
                equal_payment_found = False
                for quote_info in quotes_info:
                    if quote_info["monthlyPayment"] == total_monthly_payments:
                        # add a month to the due date for monthly_payment in amounts_due
                        due_date = quote_info["next_due_date"]
                        if isinstance(due_date, date):
                            # If due_date is a datetime.date object
                            new_due_date = due_date + relativedelta(months=1)
                            quote_info["next_due_date"] = new_due_date.strftime("%Y-%m-%d")
                        else:
                            # Handle unexpected data types
                            print(f"Unexpected due_date format: {quote_info["next_due_date"]}")
                        equal_payment_found = True

                    if equal_payment_found:
                        break
                    
                for amount in amounts_due:
                    if amount["type"] == "monthly_payment":
                        amount["amount"] = next_monthly_payment - total_monthly_payments
                        break

                total_monthly_payments = 0
            
            print("New Extra Monthly Paid amount: ", total_monthly_payments)

        
        # retrieve fees for each amount in amounts and add them to the amounts
        for amount in amounts_due:
            fees = await self.get_transaction_fees(self.application["quotes"][0]["providerShortName"], amount["amount"])
            amount["fees"] = fees

        print("Amounts: ", amounts_due)
        
        financing_details = {
            "down_payment": down_payment,
            "amount_financed": amount_financed,
            "number_of_payments": number_of_payments,
            "monthly_payment": monthly_payment,
            "pfa": pfa
        }

        autopay = True if payment_history.filter(ApplicationPayment.payment_type == 'recurring_scheduled').first() else False

        payment_info = {
            "amount": 0.0,
            "fees": {},
            "total": {},
            "quotes_info": quotes_info,
            "amounts_due": amounts_due,
            "financing_details": financing_details,
            "application_quote_number": application_quote_number,
            "application_account_number": application_account_number,
            "payment_history": payment_history,
            "autopay": autopay
        }

        return payment_info
    
    def calculate_amounts(self, payment_type, payment_method):
        amounts_due = self.calculated_data["amounts_due"]

        method = "achPayerFee" if payment_method == "ACH" else "creditCardPayerFee"

        down_payment = {
            "amount": float(0.0),
            "fee": float(0.0)
        }

        monthly_payment = {
            "amount": float(0.0),
            "fee": float(0.0)
        }

        late_payment = {
            "amount": float(0.0),
            "fee": float(0.0)
        }

        amount = float(0.0)
        fee = float(0.0)

        for amount_due in amounts_due:
            if amount_due["type"] == "down_payment":
                down_payment["amount"] = float(amount_due["amount"])
                down_payment["fee"] = float(amount_due["fees"][method])
            elif amount_due["type"] == "monthly_payment":
                monthly_payment["amount"] = float(amount_due["amount"])
                monthly_payment["fee"] = float(amount_due["fees"][method])
            elif amount_due["type"] == "late_payment":
                late_payment["amount"] = float(amount_due["amount"])
                late_payment["fee"] = float(amount_due["fees"][method])

        if payment_type == "recurring_scheduled":
            amount = monthly_payment["amount"]
            fee = monthly_payment["fee"]
        elif payment_type == "down_payment":
            amount = down_payment["amount"]
            fee = down_payment["fee"]
        elif payment_type == "monthly_payment":
            amount = monthly_payment["amount"]
            fee = monthly_payment["fee"]
        elif payment_type == "late_payment":
            amount = late_payment["amount"]
            fee = late_payment["fee"]
        elif payment_type == "monthly_down_payment":
            amount = down_payment["amount"] + monthly_payment["amount"]
            fee = down_payment["fee"] + monthly_payment["fee"]
        elif payment_type == "monthly_late_payment":
            amount = late_payment["amount"] + monthly_payment["amount"]
            fee = late_payment["fee"] + monthly_payment["fee"]
        elif payment_type == "total_payment":
            amount = down_payment["amount"] + monthly_payment["amount"] + late_payment["amount"]
            fee = down_payment["fee"] + monthly_payment["fee"] + late_payment["fee"]
        
        
        
        return {
            "amount": amount,
            "fee": fee
        }
    
    def get_quote_uid_for_payment(self, amount, payment_type):
        quote_uid = None
        
        for quote_info in self.calculated_data["quotes_info"]:
            if payment_type == "down_payment":
                if quote_info["downPaymentOpen"] == amount:
                    quote_uid = quote_info["quoteUid"]
                    break
            if payment_type == "monthly_payment":
                if quote_info["monthlyPayment"] > 0:
                    quote_uid = quote_info["quoteUid"]
                    break
            
        
        return quote_uid
    
    def push_payment(self, body_data, headers):
        print("Pushing Payment: ", body_data)
        transaction_id = 0
        """ response = self.api.make_request("POST", "/transactions", body_data, headers=headers)
        if response.status_code == 201:
            transaction_id = response.headers["Location"].split("/")[-1]
        else:
            print(f"Transaction Error")
            print(response.json())
            raise GeneralException(status_code=response.status_code, detail=response.json()["message"]) """
        
        return transaction_id