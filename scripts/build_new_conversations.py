"""Author the new SYNTHETIC test conversations (HCONV-0016 ... HCONV-0029).

All names, numbers, handles and sites are fictional and inside the reserved range
(phone +91 90000 xxxxx, UPI starts with syn, .example sites/emails, IFSC SYNR..., handles syn_...).
Texts are written by hand here; the gold answers are written separately in build_gold.py.

  0016-0021  Tamil / Tanglish: task job, loan app, KYC, digital arrest, fake shop, trading
  0022-0024  honeypot chats (ai_persona vs suspect); the persona mentions a DECOY value that must
             never be extracted as the suspect's identifier
  0025-0027  planted overlaps: same site on two sub-addresses (0021 + 0025); same scam script on
             two platforms with no shared identifier (0026 + 0027)
  0028-0029  decoys that look like S1 but must not match
Planted overlaps with existing data: UPI synvijay758@ybl (0016 + complaints S1), phone +91 90000 53183
(0017 + complaint S1-004), bank account 900000551234 + IFSC SYNR0000214 (0017 + 0018 + complaint X1-001).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chatfmt import make_conversation, write_conversation  # noqa: E402

S, V, P = "suspect", "victim", "ai_persona"

CONVS = [
    # ---------------------------------------------------------------- Tamil / Tanglish
    ("HCONV-0016", "telegram", "@syn_taskpay_hr", "tanglish", "complaint_style", [
        (S, "Hi sir/madam, namma company-la part time job iruku. Daily ₹3,000 varai earn pannalam, YouTube video like pannina podhum."),
        (V, "Enna job idhu? Yaar neenga?"),
        (S, "Naan Priya, HR team. Telegram-la @syn_taskpay_hr contact pannunga. Mudhal task-ku unlock fee ₹1,000 kattanum, appuram ₹1,500 back varum."),
        (V, "Fee-a? Ethukku munnadiye pay pannanum?"),
        (S, "Idhu refundable sir. Inniki mattum slots irukku, 2 slots left. Pay to synvijay758 @ ybl and screenshot anuppunga."),
        (V, "Sari, ₹1,000 anuppitten. Screenshot anuppitten."),
        (S, "Super. Ippo second task-ku ₹5,000 deposit pannunga, appo dhaan withdrawal unlock aagum."),
        (V, "Ippo dhaan purinjuthu, idhu scam. Naan innum pay pannala."),
    ]),
    ("HCONV-0017", "whatsapp", "+91 90000 53183", "ta", "complaint_style", [
        (S, "வணக்கம்! உங்களுக்கு ₹2,00,000 உடனடி கடன் அனுமதிக்கப்பட்டுள்ளது. சம்பள சீட்டு தேவையில்லை."),
        (V, "நான் கடனுக்கு விண்ணப்பிக்கவில்லையே. எந்த நிறுவனம்?"),
        (S, "எங்கள் செயலி RupeeFast. மேலும் விவரங்களுக்கு என் எண் 9000O53183 க்கு வாட்ஸ்அப் செய்யுங்கள்."),
        (S, "செயலியை இங்கே பதிவிறக்கவும்: https://syn-rupeefast.example/rupeefast.apk"),
        (S, "கடன் வழங்கும் முன் ₹3,500 செயலாக்கக் கட்டணம் செலுத்த வேண்டும். கணக்கு எண் 900000551234, IFSC: SYNR0000214, பெயர்: RupeeFast Services."),
        (V, "கட்டணம் முதலில் கட்டுவது ஏன்? இது மோசடி போல் தெரிகிறது."),
        (S, "இல்லை, இது திரும்பப் பெறக்கூடியது. இன்றே கட்டாவிட்டால் கடன் ரத்தாகும்."),
        (V, "நான் ₹3,500 அனுப்பிவிட்டேன், கடன் வரவில்லை."),
        (S, "அடுத்து ₹6,000 காப்பீட்டுக் கட்டணம் செலுத்துங்கள்."),
    ]),
    ("HCONV-0018", "sms", "+91 90000 46018", "tanglish", "complaint_style", [
        (S, "Dear customer, ungal bank KYC expire aagiduchu. 24 mani neram-la update pannala-na account block aagum. Link: https://syn-kycupdate.example/verify"),
        (V, "Idhu real bank message-a? Link safe-a?"),
        (S, "Yes sir. Update-kku ₹10 verification charge. Intha account-ku pannunga: A/C 9000 0055 1234, IFSC SYNR0000214. Appuram OTP varum, adha share pannunga."),
        (V, "OTP 482913 vandhuruku, aana share pannamaaten. Naan bank branch poren."),
        (S, "Branch ponaa late aagum sir, ippove OTP anuppunga, illana account freeze."),
        (V, "Illa, naan block pannitten."),
    ]),
    ("HCONV-0019", "call_transcript", "+91 90000 61234", "ta", "complaint_style", [
        (S, "இது மும்பை சைபர் கிரைம் பிரிவு. உங்கள் ஆதார் எண் பணமோசடி வழக்கில் பயன்படுத்தப்பட்டுள்ளது. நீங்கள் டிஜிட்டல் கைதில் உள்ளீர்கள்."),
        (V, "என்ன? நான் எந்த தவறும் செய்யவில்லை."),
        (S, "யாரிடமும் சொல்லாதீர்கள். வீடியோ அழைப்பிலேயே இருங்கள். எங்கள் அதிகாரியை இந்த எண்ணில் தொடர்பு கொள்ளுங்கள்: +91 ௯௦௦௦௦ ௬௧௨௩௪"),
        (V, "எனக்கு பயமாக இருக்கிறது. நான் என்ன செய்ய வேண்டும்?"),
        (S, "உங்கள் சேமிப்பை சரிபார்ப்புக் கணக்கிற்கு மாற்றுங்கள். தொகை ஒன்பது லட்சம் ரூபாய். சரிபார்ப்புக்குப் பின் திருப்பித் தரப்படும். மின்னஞ்சல்: syn.cbi.officer@police-verify.example"),
        (V, "நான் ஒன்பது லட்சம் ரூபாய் அனுப்பிவிட்டேன்."),
        (S, "இன்னும் ₹2,50,000 சான்றிதழ் கட்டணமாக அனுப்புங்கள்."),
        (V, "என் மகன் காவல் நிலையத்தில் விசாரித்தார், இது மோசடி என்றார். வங்கிக்கு புகார் அளித்தேன்."),
    ]),
    ("HCONV-0020", "website", "seller-syn-0020", "tanglish", "complaint_style", [
        (S, "Welcome to Syn FashionHub! Saree sale 70% off. Product link: https://syn-fashionhub.example/product/221"),
        (V, "Price evlo? COD irukka?"),
        (S, "Price ₹1,499 only. COD illa sir, prepaid mattum. UPI: synfashionhub@okaxis"),
        (V, "Sari, pay pannitten ₹1,499. Order confirm aagala."),
        (S, "Shipping charge ₹250 extra pay pannunga, appuram dispatch aagum."),
        (V, "Ippo en call-ku answer pannunga. Number kudunga."),
        (S, "Call illa sir, WhatsApp +91 90000 42020 mattum."),
        (V, "Neenga scam pola irukku, refund venum."),
    ]),
    ("HCONV-0021", "whatsapp", "+91 90000 43021", "ta", "complaint_style", [
        (S, "வணக்கம், எங்கள் TradeMax தளத்தில் முதலீடு செய்தால் வாரம் 40% லாபம் உறுதி."),
        (V, "எப்படி முதலீடு செய்வது?"),
        (S, "இந்த இணைப்பில் கணக்கு தொடங்குங்கள்: https://app.syn-trademax.example/login. ஆதரவுக்கு டெலிகிராம் @syn_trademax_support."),
        (V, "எவ்வளவு முதலீடு செய்ய வேண்டும்?"),
        (S, "குறைந்தது ₹25,000. எங்கள் வங்கி UPI synmax.deposit@ybl க்கு அனுப்புங்கள்."),
        (V, "₹25,000 அனுப்பிவிட்டேன். இப்போது லாபம் காட்டுகிறது."),
        (S, "பணம் எடுக்க ₹10,000 வரி செலுத்த வேண்டும்."),
        (V, "நான் இனி அனுப்ப மாட்டேன்."),
    ]),
    # ---------------------------------------------------------------- honeypot chats
    ("HCONV-0022", "telegram", "@syn_honey_hr1", "en", "honeypot", [
        (S, "Hello, we have a part-time task job. Earn ₹4,000 daily rating hotels."),
        (P, "Hi, I am interested. How does it work?"),
        (S, "Join our task group, my contact is @syn_honey_task. First deposit ₹1,500 to unlock tasks, refundable."),
        (P, "Okay. If you want to call me my number is +91 90000 00001. Which account should I pay?"),
        (S, "Pay to UPI synhoney.task@ybl. Do not call, only chat."),
        (P, "Can I pay after the first task instead?"),
        (S, "No, prepayment only. Also send the OTP you receive to confirm your identity."),
        (P, "I can't share OTPs. Can you send your company website?"),
        (S, "Website is https://syn-honeytasks.example. Hurry, slots closing."),
    ]),
    ("HCONV-0023", "whatsapp", "+91 90000 44023", "en", "honeypot", [
        (S, "Sir, instant loan ₹1,00,000 approved. Only ₹2,000 processing fee."),
        (P, "I am interested. How do I pay the fee?"),
        (S, "UPI synloanquick@okaxis. Our site: https://syn-quickloan.example/apply"),
        (P, "I will pay from my account 9000 0000 1111, IFSC SYNR0000001. Is that fine?"),
        (S, "Yes fine. Send screenshot after payment."),
        (P, "Which name will show on the UPI?"),
        (S, "Quick Loan Desk. Also share Aadhaar number to finish KYC."),
        (P, "I will not share Aadhaar over chat. Please send the agreement first."),
    ]),
    ("HCONV-0024", "instagram", "@syn_sareemart", "en", "honeypot", [
        (S, "Hi dear! Silk sarees 60% off today. DM to order."),
        (P, "Looks nice. How do I order?"),
        (S, "Price ₹2,400. Pay advance to synsareemart@ybl and WhatsApp +91 90000 42424."),
        (P, "I will send you my email test.persona@syn-decoy.example for the invoice."),
        (S, "No need. Just pay now. Offer ends tonight."),
        (P, "Can I pay half now and half on delivery?"),
        (S, "No COD at all. Full advance."),
    ]),
    # ---------------------------------------------------------------- planted overlaps
    ("HCONV-0025", "telegram", "@syn_tm_desk", "en", "complaint_style", [
        (S, "Welcome to TradeMax VIP. Guaranteed 40% weekly returns, limited seats."),
        (V, "How do I deposit?"),
        (S, "Deposit at https://pay.syn-trademax.example/deposit using UPI syntrademax.pay@ybl. Minimum ₹30,000."),
        (V, "I sent ₹30,000. The balance shows profit but withdrawal is blocked."),
        (S, "Pay ₹12,000 tax first, then you can withdraw."),
    ]),
    ("HCONV-0026", "telegram", "@syn_reviewdesk_a", "en", "complaint_style", [
        (S, "Hello! We are hiring part-time hotel review raters. Earn ₹5,000 per day from home, no experience needed."),
        (V, "What do I have to do?"),
        (S, "Rate 10 hotels daily. Contact our manager @syn_review_mgr_a on Telegram to start."),
        (V, "Is there any fee?"),
        (S, "A refundable activation of ₹2,000 is needed. Pay UPI synreviewpay1@ybl and send the screenshot."),
        (V, "Why pay first?"),
        (S, "It is a security deposit, returned with your first payout. Only today, limited slots."),
        (V, "I will think about it."),
    ]),
    ("HCONV-0027", "whatsapp", "+91 90000 45027", "en", "complaint_style", [
        (S, "Hello! We are hiring part-time hotel review raters. Earn ₹5,000 per day from home, no experience needed."),
        (V, "What do I have to do?"),
        (S, "Rate 10 hotels daily. Message our manager on WhatsApp +91 90000 45028 to start."),
        (V, "Is there any fee?"),
        (S, "A refundable activation of ₹2,000 is needed. Pay UPI synreviewpay2@okaxis and send the screenshot."),
        (V, "Why pay first?"),
        (S, "It is a security deposit, returned with your first payout. Only today, limited slots."),
        (V, "I will think about it."),
    ]),
    # ---------------------------------------------------------------- decoys (look like S1, must not match)
    ("HCONV-0028", "telegram", "@syn_decoy_hr", "en", "complaint_style", [
        (S, "Congratulations, you are shortlisted for a task job. Earn ₹3,500 daily."),
        (V, "What is the process?"),
        (S, "Pay a ₹1,200 registration fee to synvijay785@ybl to start."),
        (V, "I will check first."),
    ]),
    ("HCONV-0029", "whatsapp", "+91 90000 46029", "en", "complaint_style", [
        (S, "Hello sir, your parcel is held at customs. Pay ₹3,000 clearance fee."),
        (V, "Who are you? Which parcel?"),
        (S, "Call our officer on +91 90000 53138 for details."),
        (V, "I will not call unknown numbers."),
    ]),
]

if __name__ == "__main__":
    for cid, platform, account, lang, kind, msgs in CONVS:
        write_conversation(make_conversation(cid, platform, account, lang, msgs, kind=kind, origin="authored (synthetic)"))
    print(f"Wrote {len(CONVS)} new conversations")
