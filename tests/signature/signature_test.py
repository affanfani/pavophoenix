from app.utils.signature import send_signing_invites


if __name__ == "__main__":
    signer1_email = "jonahease@gmail.com"
    signer2_email = "ease.spam@gmail.com"
    pdf_url = "https://secure.financepro.net/financepro/quote/FinanceAgreement.aspx?auto=e+p9QNfPoL0M8RumBNN5dYbVAC7u+nuUtyvGCmTeSp4BeD/z8FbjNT1NsRx8WDzZM+UlYiKT5mAIiylh+dyDaw=="

    response = send_signing_invites(signer1_email, signer2_email, pdf_url)
    print(response)
