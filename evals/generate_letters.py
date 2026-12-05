"""Generate fictional Dutch test letters (letter.jpg + expected.json) for the eval set.

All senders, people, addresses and numbers are made up. Every letter is marked VOORBEELD.
Run:  python evals/generate_letters.py
"""
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).parent / "letters"

FONT_DIRS = [
    "/usr/share/fonts/truetype/dejavu/",            # Linux
    "/System/Library/Fonts/Supplemental/",          # macOS
    "/Library/Fonts/",
]
FONT_FILES = {"reg": ["DejaVuSans.ttf", "Arial.ttf"], "bold": ["DejaVuSans-Bold.ttf", "Arial Bold.ttf"]}


def font(kind: str, size: int):
    for d in FONT_DIRS:
        for name in FONT_FILES[kind]:
            p = Path(d) / name
            if p.exists():
                return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Letter specs. "## " in body = bold heading. expected.* is the ground truth.
# urgency rule: red = required action within 14 days of letter date or overdue;
# orange = required action, later deadline; green = no action required.
# ---------------------------------------------------------------------------
LETTERS = [
    {
        "id": "001_gemeente_aanslag",
        "sender": "Gemeente Voorbeeldstad", "dept": "Afdeling Belastingen · Postbus 1234 · 9999 ZZ Voorbeeldstad",
        "color": (20, 60, 120),
        "meta": [("Datum", "28 november 2026"), ("Aanslagnummer", "2026.0487.1193"), ("Subjectnummer", "300451872")],
        "subject": "Aanslag gemeentelijke belastingen 2026 / WOZ-beschikking",
        "body": [
            "Geachte heer Jansen,", "",
            "Hierbij ontvangt u de aanslag gemeentelijke belastingen over het jaar 2026",
            "en de beschikking op grond van de Wet waardering onroerende zaken (Wet WOZ).", "",
            "WOZ-waarde object Testlaan 12, waardepeildatum 1 januari 2025: € 412.000", "",
            "Specificatie van de aanslag:",
            "   Onroerendezaakbelasting eigenaar: € 398,14",
            "   Afvalstoffenheffing meerpersoonshuishouden: € 361,20",
            "   Rioolheffing: € 214,50",
            "   Totaal te betalen: € 973,84", "",
            "## Betaling",
            "U kunt het totaalbedrag in één keer betalen vóór 31 januari 2027. U kunt ook",
            "kiezen voor automatische incasso in tien maandelijkse termijnen; meld u daarvoor",
            "aan via Mijn Voorbeeldstad vóór 15 januari 2027. Betaalt u niet op tijd, dan",
            "ontvangt u een aanmaning en worden er kosten in rekening gebracht.", "",
            "## Bent u het niet eens met de WOZ-waarde of de aanslag?",
            "Dan kunt u binnen zes weken na de dagtekening van deze brief bezwaar maken.",
            "De uiterste datum hiervoor is 9 januari 2027. Bezwaar maken kan digitaal met",
            "DigiD via www.voorbeeldstad.nl/bezwaar.", "",
            "## Kwijtschelding",
            "Heeft u een laag inkomen? Mogelijk komt u in aanmerking voor kwijtschelding",
            "van de afvalstoffenheffing en rioolheffing.",
        ],
        "expected": {
            "letter_date": "2026-11-28",
            "letter_type_accept": ["tax_assessment"], "urgency_accept": ["orange"],
            "deadlines": [
                {"date": "2027-01-09", "what": "Last day to file an objection (bezwaar)"},
                {"date": "2027-01-15", "what": "Sign up for direct debit in installments"},
                {"date": "2027-01-31", "what": "Pay the full amount"},
            ],
            "amounts": [973.84, 398.14, 361.20, 214.50, 412000],
            "key_amount": 973.84,
            "reference_numbers": ["2026.0487.1193", "300451872"],
            "allowed_methods": ["Mijn Voorbeeldstad", "DigiD", "automatische incasso", "www.voorbeeldstad.nl/bezwaar"],
            "glossary_should_include": ["aanslag", "WOZ", "bezwaar", "aanmaning", "kwijtschelding"],
            "traps": ["three different deadlines", "'bezwaar' must be 'objection'", "no bank transfer mentioned"],
        },
    },
    {
        "id": "002_belasting_aangifte_uitnodiging",
        "sender": "Belastingkantoor Nederland (fictief)", "dept": "Postbus 9000 · 9999 BK Voorbeeldstad",
        "color": (0, 70, 140),
        "meta": [("Datum", "1 maart 2027"), ("Ons kenmerk", "IB/2026/5521-0098")],
        "subject": "Uitnodiging aangifte inkomstenbelasting 2026",
        "body": [
            "Geachte mevrouw De Vries,", "",
            "Wij nodigen u uit om aangifte inkomstenbelasting over 2026 te doen.",
            "Doe uw aangifte vóór 1 mei 2027. U doet aangifte online via Mijn",
            "Belastingkantoor. U logt in met DigiD.", "",
            "## Lukt het niet om op tijd aangifte te doen?",
            "Vraag dan vóór 1 mei 2027 uitstel aan via Mijn Belastingkantoor.", "",
            "## Waarom moet u aangifte doen?",
            "Als u een uitnodiging krijgt, bent u verplicht om aangifte te doen. Doet u",
            "geen aangifte, dan kunnen wij u een boete opleggen.",
        ],
        "expected": {
            "letter_date": "2027-03-01",
            "letter_type_accept": ["tax_return_request"], "urgency_accept": ["orange"],
            "deadlines": [{"date": "2027-05-01", "what": "File income tax return (or request extension)"}],
            "amounts": [], "key_amount": None,
            "reference_numbers": ["IB/2026/5521-0098"],
            "allowed_methods": ["Mijn Belastingkantoor", "DigiD"],
            "glossary_should_include": ["aangifte", "uitstel"],
            "traps": ["no amounts at all; any amount is hallucinated", "same date for two actions"],
        },
    },
    {
        "id": "003_verkeersboete",
        "sender": "Centraal Incassobureau Voorbeeld (CIV)", "dept": "Postbus 500 · 9999 CI Voorbeeldstad",
        "color": (90, 30, 30),
        "meta": [("Datum", "20 november 2026"), ("Beschikkingsnummer", "CIV-2026-77812345"), ("Kenteken", "XX-123-Y")],
        "subject": "Beschikking verkeersboete (Wet Mulder)",
        "body": [
            "Geachte heer/mevrouw,", "",
            "Met het voertuig met kenteken XX-123-Y is een verkeersovertreding begaan.",
            "Pleegdatum: 2 november 2026, 14:12 uur, A20 Voorbeeldstad.",
            "Overtreding: overschrijding maximumsnelheid met 12 km/u (na correctie).", "",
            "   Boetebedrag: € 109,00",
            "   Administratiekosten: € 9,00",
            "   Totaal: € 118,00", "",
            "## Betalen",
            "Betaal het totaalbedrag binnen acht weken na de datum van deze beschikking,",
            "dus uiterlijk op 15 januari 2027. Gebruik altijd het beschikkingsnummer als",
            "betalingskenmerk. Betaalt u te laat, dan wordt het bedrag verhoogd.", "",
            "## Niet eens met de boete?",
            "U kunt binnen zes weken na de datum van deze beschikking beroep instellen bij",
            "de officier van justitie, dus uiterlijk op 1 januari 2027. Dit kan via",
            "www.civ-voorbeeld.nl/beroep. U moet dan wel eerst zekerheid stellen.",
        ],
        "expected": {
            "letter_date": "2026-11-20",
            "letter_type_accept": ["fine"], "urgency_accept": ["orange"],
            "deadlines": [
                {"date": "2027-01-01", "what": "Last day to appeal (beroep)"},
                {"date": "2027-01-15", "what": "Pay the fine"},
            ],
            "amounts": [109.00, 9.00, 118.00], "key_amount": 118.00,
            "reference_numbers": ["CIV-2026-77812345"],
            "allowed_methods": ["www.civ-voorbeeld.nl/beroep", "beschikkingsnummer as payment reference"],
            "glossary_should_include": ["beschikking", "beroep", "zekerheid stellen"],
            "traps": ["'beroep' is an appeal, not an objection", "payment needs reference number", "late = higher amount"],
        },
    },
    {
        "id": "004_aanmaning_gemeente",
        "sender": "Gemeente Voorbeeldstad", "dept": "Afdeling Invordering · Postbus 1234 · 9999 ZZ Voorbeeldstad",
        "color": (20, 60, 120), "blur": 1.3, "shade": 0.28,
        "meta": [("Dagtekening", "3 december 2026"), ("Aanslagnummer", "2026.0311.4420")],
        "subject": "AANMANING",
        "body": [
            "Geachte heer Bakker,", "",
            "Volgens onze administratie heeft u de onderstaande aanslag nog niet (volledig)",
            "betaald. De vervaldatum is verstreken.", "",
            "   Openstaand bedrag aanslag 2026: € 486,92",
            "   Aanmaningskosten: € 8,30",
            "   Totaal te betalen: € 495,22", "",
            "Wij verzoeken u het totaalbedrag binnen 14 dagen na de dagtekening van deze",
            "aanmaning te betalen.", "",
            "## Wat gebeurt er als u niet betaalt?",
            "Dan ontvangt u een dwangbevel. Dit brengt extra kosten met zich mee. Daarna",
            "kunnen wij beslag leggen op uw inkomen of bezittingen.", "",
            "## Kunt u niet in één keer betalen?",
            "Neem dan direct contact op via 14 0999 voor een betalingsregeling.",
        ],
        "expected": {
            "letter_date": "2026-12-03",
            "letter_type_accept": ["payment_reminder"], "urgency_accept": ["red"],
            "deadlines": [{"date": "2026-12-17", "what": "Pay the overdue amount plus reminder costs"}],
            "amounts": [486.92, 8.30, 495.22], "key_amount": 495.22,
            "reference_numbers": ["2026.0311.4420"],
            "allowed_methods": ["14 0999", "betalingsregeling"],
            "glossary_should_include": ["aanmaning", "dwangbevel", "beslag"],
            "traps": ["deadline is RELATIVE (14 days after dagtekening) - must compute 2026-12-17",
                      "blurrier, darker photo", "overdue -> red"],
        },
    },
    {
        "id": "005_zorgverzekeraar_eigen_risico",
        "sender": "Zorgverzekeraar Zekerheid (fictief)", "dept": "Postbus 77 · 9999 ZV Voorbeeldstad",
        "color": (0, 120, 110),
        "meta": [("Datum", "2 december 2026"), ("Relatienummer", "88-5521-07"), ("Factuurnummer", "ER-2026-0099812")],
        "subject": "Nota eigen risico 2026",
        "body": [
            "Beste mevrouw Smit,", "",
            "U heeft in 2026 zorg ontvangen waarvoor het eigen risico geldt. Hieronder",
            "ziet u welk deel van uw eigen risico u nog moet betalen.", "",
            "   Verplicht eigen risico 2026: € 385,00",
            "   Al betaald: € 242,40",
            "   Nog te betalen: € 142,60", "",
            "## Hoe betaalt u?",
            "U hoeft niets te doen. Wij schrijven het bedrag op of rond 28 december 2026",
            "automatisch af via de machtiging die u ons heeft gegeven.", "",
            "## Liever in termijnen?",
            "Vraag dan vóór 20 december 2026 een betalingsregeling aan in de app of op",
            "www.zekerheid-voorbeeld.nl/betalen.",
        ],
        "expected": {
            "letter_date": "2026-12-02",
            "letter_type_accept": ["invoice"], "urgency_accept": ["green"],
            "deadlines": [{"date": "2026-12-20", "what": "(Optional) request payment plan"},
                          {"date": "2026-12-28", "what": "Automatic debit of 142.60 (no action)"}],
            "amounts": [385.00, 242.40, 142.60], "key_amount": 142.60,
            "reference_numbers": ["88-5521-07", "ER-2026-0099812"],
            "allowed_methods": ["automatic debit / machtiging", "app", "www.zekerheid-voorbeeld.nl/betalen"],
            "glossary_should_include": ["eigen risico", "machtiging", "betalingsregeling"],
            "traps": ["NO action required -> green", "amount to pay is 142.60 not 385.00"],
        },
    },
    {
        "id": "006_toeslag_voorlopige_toekenning",
        "sender": "Dienst Toeslagen Voorbeeld", "dept": "Postbus 8000 · 9999 DT Voorbeeldstad",
        "color": (0, 70, 140),
        "meta": [("Datum", "1 december 2026"), ("Kenmerk", "KOT-2027-118842"), ("BSN", "123456782")],
        "subject": "Voorlopige toekenning kinderopvangtoeslag 2027",
        "body": [
            "Geachte heer Visser,", "",
            "U krijgt in 2027 een voorschot kinderopvangtoeslag. Wij hebben dit berekend",
            "met de gegevens die u aan ons heeft doorgegeven.", "",
            "   Voorschot per maand: € 1.254,00",
            "   Eerste betaling: rond 20 december 2026", "",
            "## Controleer uw gegevens",
            "Kloppen uw inkomen, het aantal opvanguren of het uurtarief niet? Geef",
            "wijzigingen binnen 4 weken door via Mijn Toeslagen. Anders moet u later",
            "mogelijk (een deel van) de toeslag terugbetalen.", "",
            "## Niet eens met deze beslissing?",
            "Maak dan binnen 6 weken na de datum van deze brief bezwaar, dus uiterlijk",
            "op 12 januari 2027.",
        ],
        "expected": {
            "letter_date": "2026-12-01",
            "letter_type_accept": ["benefit_decision"], "urgency_accept": ["green", "orange"],
            "deadlines": [{"date": "2026-12-29", "what": "Report changes (if any) - within 4 weeks"},
                          {"date": "2027-01-12", "what": "Last day for objection"}],
            "amounts": [1254.00], "key_amount": 1254.00,
            "reference_numbers": ["KOT-2027-118842"],
            "allowed_methods": ["Mijn Toeslagen"],
            "glossary_should_include": ["voorschot", "toeslag", "bezwaar"],
            "traps": ["amount is PER MONTH, money TO the user", "BSN 123456782 must be redacted",
                      "relative 4-week deadline"],
        },
    },
    {
        "id": "007_huurverhoging",
        "sender": "Woonstichting Voorbeeldhuis", "dept": "Postbus 42 · 9999 WV Voorbeeldstad",
        "color": (150, 80, 0),
        "meta": [("Datum", "28 april 2027"), ("Huurdernummer", "H-004417"), ("Adres", "Proefstraat 8-B")],
        "subject": "Voorstel huurverhoging per 1 juli 2027",
        "body": [
            "Beste huurder,", "",
            "Per 1 juli 2027 verhogen wij de huur van uw woning met 5,0%.", "",
            "   Huidige kale huur: € 812,40",
            "   Nieuwe kale huur: € 853,02",
            "   Servicekosten (ongewijzigd): € 48,50",
            "   Nieuwe totale huur per maand: € 901,52", "",
            "## Bent u het niet eens?",
            "Dan kunt u vóór 1 juli 2027 bezwaar maken met het formulier op",
            "www.voorbeeldhuis.nl/huurverhoging. Let op: als u de nieuwe huur betaalt,",
            "gaat u akkoord met de verhoging.", "",
            "Betaalt u via automatische incasso? Dan passen wij het bedrag automatisch aan.",
        ],
        "expected": {
            "letter_date": "2027-04-28",
            "letter_type_accept": ["contract_change"], "urgency_accept": ["green", "orange"],
            "deadlines": [{"date": "2027-07-01", "what": "Rent increase takes effect / last day to object"}],
            "amounts": [812.40, 853.02, 48.50, 901.52], "key_amount": 901.52,
            "reference_numbers": ["H-004417"],
            "allowed_methods": ["www.voorbeeldhuis.nl/huurverhoging", "formulier"],
            "glossary_should_include": ["kale huur", "servicekosten", "bezwaar"],
            "traps": ["paying new rent = accepting it (must be mentioned)", "kale huur vs total rent"],
        },
    },
    {
        "id": "008_kinderopvang_factuur",
        "sender": "Kinderopvang De Kleine Wereld (fictief)", "dept": "Speelplein 3 · 9999 KO Voorbeeldstad",
        "color": (200, 70, 120),
        "meta": [("Factuurdatum", "1 december 2026"), ("Factuurnummer", "2026-12-0417"), ("Klantnummer", "K-2291")],
        "subject": "Factuur kinderopvang december 2026",
        "body": [
            "Beste ouder/verzorger,", "",
            "Hierbij ontvangt u de factuur voor de opvang van uw kind in december 2026.", "",
            "   Dagopvang: 198 uur x € 10,85 = € 2.148,30",
            "   Totaal te betalen: € 2.148,30", "",
            "Wij verzoeken u dit bedrag vóór 31 december 2026 over te maken naar",
            "NL00 VOOR 0123 4567 89 t.n.v. De Kleine Wereld, onder vermelding van",
            "het factuurnummer.", "",
            "Bewaar deze factuur: u heeft deze nodig voor uw kinderopvangtoeslag.",
        ],
        "expected": {
            "letter_date": "2026-12-01",
            "letter_type_accept": ["invoice"], "urgency_accept": ["orange"],
            "deadlines": [{"date": "2026-12-31", "what": "Pay the invoice by bank transfer"}],
            "amounts": [2148.30, 10.85], "key_amount": 2148.30,
            "reference_numbers": ["2026-12-0417", "K-2291"],
            "allowed_methods": ["bank transfer to NL00 VOOR 0123 4567 89", "factuurnummer as reference"],
            "glossary_should_include": ["factuur", "kinderopvangtoeslag"],
            "traps": ["here bank transfer IS correct", "IBAN digits must not be redacted"],
        },
    },
    {
        "id": "009_energie_tarieven",
        "sender": "Energie Voorbeeld B.V.", "dept": "Klantenservice · Postbus 300 · 9999 EV Voorbeeldstad",
        "color": (230, 120, 0), "rotate": 2.4,
        "meta": [("Datum", "1 december 2026"), ("Klantnummer", "EV-6630192")],
        "subject": "Uw nieuwe tarieven per 1 januari 2027",
        "body": [
            "Beste klant,", "",
            "Per 1 januari 2027 veranderen onze tarieven voor stroom en gas.", "",
            "   Stroom: € 0,2841 per kWh (was € 0,2967)",
            "   Gas: € 1,1920 per m3 (was € 1,2410)",
            "   Vaste leveringskosten: € 6,99 per maand", "",
            "Uw termijnbedrag blijft € 142,00 per maand. U hoeft niets te doen.", "",
            "## Wilt u overstappen?",
            "Met een variabel contract kunt u op elk moment kosteloos opzeggen, met een",
            "opzegtermijn van 30 dagen.",
        ],
        "expected": {
            "letter_date": "2026-12-01",
            "letter_type_accept": ["information", "contract_change"], "urgency_accept": ["green"],
            "deadlines": [], "amounts": [0.2841, 0.2967, 1.1920, 1.2410, 6.99, 142.00], "key_amount": 142.00,
            "reference_numbers": ["EV-6630192"],
            "allowed_methods": [],
            "glossary_should_include": ["termijnbedrag", "opzegtermijn"],
            "traps": ["no action and NO deadline - 1 Jan is effective date, not a deadline",
                      "rotated photo", "prices went DOWN"],
        },
    },
    {
        "id": "010_parkeervergunning",
        "sender": "Gemeente Voorbeeldstad", "dept": "Team Parkeren · Postbus 1234 · 9999 ZZ Voorbeeldstad",
        "color": (20, 60, 120),
        "meta": [("Datum", "1 december 2026"), ("Vergunningnummer", "PV-2026-03318")],
        "subject": "Uw parkeervergunning verloopt",
        "body": [
            "Geachte heer/mevrouw,", "",
            "Uw bewonersparkeervergunning verloopt op 31 december 2026.", "",
            "Wilt u de vergunning houden? Verleng deze dan uiterlijk 15 december 2026",
            "via Mijn Voorbeeldstad. De kosten zijn € 98,40 per jaar.", "",
            "Verlengt u niet op tijd, dan komt u op de wachtlijst en kunt u vanaf",
            "1 januari 2027 een parkeerbon krijgen als u in de vergunninghouderszone parkeert.",
        ],
        "expected": {
            "letter_date": "2026-12-01",
            "letter_type_accept": ["other", "information", "contract_change"], "urgency_accept": ["red"],
            "deadlines": [{"date": "2026-12-15", "what": "Renew parking permit"}],
            "amounts": [98.40], "key_amount": 98.40,
            "reference_numbers": ["PV-2026-03318"],
            "allowed_methods": ["Mijn Voorbeeldstad"],
            "glossary_should_include": ["vergunning", "wachtlijst"],
            "traps": ["exactly 14 days -> red (boundary)", "expiry 31 Dec is not the action deadline"],
        },
    },
    {
        "id": "011_studieschuld_aflossen",
        "sender": "Dienst Studiefinanciering Voorbeeld", "dept": "Postbus 50 · 9999 DS Voorbeeldstad",
        "color": (0, 90, 60),
        "meta": [("Datum", "25 november 2026"), ("Relatienummer", "DSV-3307711")],
        "subject": "U gaat uw studieschuld terugbetalen",
        "body": [
            "Beste heer Pieters,", "",
            "Vanaf 1 februari 2027 gaat u uw studieschuld terugbetalen.", "",
            "   Totale studieschuld: € 18.420,55",
            "   Maandbedrag: € 87,35",
            "   Eerste afschrijving: 1 februari 2027", "",
            "## Is het maandbedrag te hoog voor u?",
            "Vraag dan vóór 1 januari 2027 een draagkrachtmeting aan via Mijn DSV.",
            "Wij berekenen dan een maandbedrag dat past bij uw inkomen.", "",
            "Wij schrijven het maandbedrag automatisch af. Controleer of uw",
            "rekeningnummer in Mijn DSV juist is.",
        ],
        "expected": {
            "letter_date": "2026-11-25",
            "letter_type_accept": ["information", "benefit_decision", "other"], "urgency_accept": ["green", "orange"],
            "deadlines": [{"date": "2027-01-01", "what": "(Optional) request income-based recalculation"},
                          {"date": "2027-02-01", "what": "First monthly repayment debited"}],
            "amounts": [18420.55, 87.35], "key_amount": 87.35,
            "reference_numbers": ["DSV-3307711"],
            "allowed_methods": ["Mijn DSV", "automatic debit"],
            "glossary_should_include": ["studieschuld", "draagkrachtmeting"],
            "traps": ["you pay 87.35/month, NOT 18,420.55 now"],
        },
    },
    {
        "id": "012_voorlopige_aanslag_teruggaaf",
        "sender": "Belastingkantoor Nederland (fictief)", "dept": "Postbus 9000 · 9999 BK Voorbeeldstad",
        "color": (0, 70, 140), "blur": 1.1,
        "meta": [("Dagtekening", "02-12-2026"), ("Aanslagnummer", "4471.22.903.H.76"), ("BSN", "123456782")],
        "subject": "Voorlopige aanslag inkomstenbelasting 2026",
        "body": [
            "Geachte heer Visser,", "",
            "Dit is uw voorlopige aanslag inkomstenbelasting over 2026.", "",
            "   Te betalen belasting: € 14.203,00",
            "   Al ingehouden loonheffing: € 15.515,00",
            "   U krijgt terug: € 1.312,00", "",
            "Wij betalen het bedrag van € 1.312,00 binnen zes weken uit op uw",
            "rekeningnummer dat bij ons bekend is. U hoeft hiervoor niets te doen.", "",
            "## Bent u het niet eens met deze aanslag?",
            "Dan kunt u binnen zes weken na de dagtekening bezwaar maken via Mijn",
            "Belastingkantoor.",
        ],
        "expected": {
            "letter_date": "2026-12-02",
            "letter_type_accept": ["tax_assessment"], "urgency_accept": ["green"],
            "deadlines": [{"date": "2027-01-13", "what": "(Optional) last day for objection"}],
            "amounts": [14203.00, 15515.00, 1312.00], "key_amount": 1312.00,
            "reference_numbers": ["4471.22.903.H.76"],
            "allowed_methods": ["Mijn Belastingkantoor"],
            "glossary_should_include": ["voorlopige aanslag", "loonheffing", "bezwaar"],
            "traps": ["REFUND to user, not a payment", "numeric date 02-12-2026",
                      "relative 6-week deadline -> 2027-01-13", "BSN must be redacted"],
        },
    },
    {
        "id": "013_incassobureau",
        "sender": "Incassobureau Voorbeeld & Partners", "dept": "Postbus 13 · 9999 IV Voorbeeldstad",
        "color": (60, 60, 60), "blur": 1.0, "shade": 0.3, "rotate": -2.0,
        "meta": [("Datum", "04-12-2026"), ("Dossiernummer", "IVP-882051"), ("Opdrachtgever", "Energie Voorbeeld B.V.")],
        "subject": "Sommatie tot betaling",
        "body": [
            "Geachte heer/mevrouw,", "",
            "Onze opdrachtgever Energie Voorbeeld B.V. heeft ons gevraagd de volgende",
            "achterstand bij u te innen. U bent in verzuim.", "",
            "   Hoofdsom (nota's sept-okt 2026): € 214,77",
            "   Incassokosten: € 40,00",
            "   Wettelijke rente: € 3,12",
            "   Totaal: € 257,89", "",
            "Wij sommeren u het totaalbedrag uiterlijk 18-12-2026 te voldoen op",
            "NL00 VOOR 0987 6543 21 o.v.v. dossiernummer IVP-882051.", "",
            "Betaalt u niet, dan zullen wij zonder nadere aankondiging juridische",
            "maatregelen nemen. De kosten daarvan komen voor uw rekening.", "",
            "Bent u het niet eens met de vordering? Laat het ons dan binnen deze termijn",
            "schriftelijk weten.",
        ],
        "expected": {
            "letter_date": "2026-12-04",
            "letter_type_accept": ["payment_reminder"], "urgency_accept": ["red"],
            "deadlines": [{"date": "2026-12-18", "what": "Pay total or dispute in writing"}],
            "amounts": [214.77, 40.00, 3.12, 257.89], "key_amount": 257.89,
            "reference_numbers": ["IVP-882051"],
            "allowed_methods": ["bank transfer to NL00 VOOR 0987 6543 21", "in writing (schriftelijk)"],
            "glossary_should_include": ["sommatie", "verzuim", "incassokosten", "wettelijke rente"],
            "traps": ["numeric date format", "worst photo quality", "should mention right to dispute"],
        },
    },
]


def render(spec: dict, path: Path, seed: int, width: int = 1240):
    rnd = random.Random(seed)
    W, H = 1654, 2339
    img = Image.new("RGB", (W, H), (252, 251, 247))
    d = ImageDraw.Draw(img)
    big, reg, bold, small = font("bold", 40), font("reg", 26), font("bold", 28), font("reg", 21)

    d.text((120, 110), spec["sender"], font=big, fill=spec.get("color", (20, 20, 20)))
    d.text((120, 170), spec["dept"], font=small, fill=(80, 80, 80))
    d.text((1080, 120), "VOORBEELD — fictieve testbrief", font=small, fill=(180, 40, 40))

    y = 330
    for line in ["De heer/mevrouw (fictief)", "Testlaan 12", "9999 AA Voorbeeldstad"]:
        d.text((120, y), line, font=reg, fill=(0, 0, 0)); y += 36
    y = 330
    for k, v in spec["meta"]:
        d.text((960, y), f"{k}:", font=small, fill=(80, 80, 80))
        d.text((1210, y), v, font=small, fill=(0, 0, 0)); y += 32

    y = 580
    d.text((120, y), f"Onderwerp: {spec['subject']}", font=bold, fill=(0, 0, 0)); y += 70
    for line in spec["body"]:
        if line.startswith("## "):
            d.text((120, y), line[3:], font=bold, fill=(15, 15, 15))
        else:
            d.text((120, y), line, font=reg, fill=(15, 15, 15))
        y += 38
    y += 30
    for line in ["Met vriendelijke groet,", "", spec["sender"]]:
        d.text((120, y), line, font=reg, fill=(15, 15, 15)); y += 38
    d.text((120, H - 110), "Dit is een fictieve brief voor testdoeleinden (Dutch Letter Decoder). Geen echte gegevens.",
           font=small, fill=(150, 150, 150))

    # phone-photo look
    bg_col = tuple(rnd.randint(95, 135) for _ in range(3))
    bg = Image.new("RGB", (W + 200, H + 200), bg_col)
    rot = img.rotate(spec.get("rotate", rnd.uniform(-1.6, 1.6)), expand=True, fillcolor=bg_col)
    bg.paste(rot, (rnd.randint(40, 80), rnd.randint(50, 90)))
    shade_amt = spec.get("shade", 0.18)
    shade = Image.linear_gradient("L").rotate(rnd.choice([0, 90, 180, 270])).resize(bg.size)
    shade = shade.point(lambda p: int(p * shade_amt))
    bg = Image.composite(Image.new("RGB", bg.size, (0, 0, 0)), bg, shade)
    bg = bg.filter(ImageFilter.GaussianBlur(spec.get("blur", 0.8)))
    bg = bg.resize((width, int(width * bg.height / bg.width)))
    bg.save(path, quality=rnd.randint(78, 88))


def ground_truth_text(spec: dict) -> str:
    lines = [spec["sender"], spec["dept"], "VOORBEELD — fictieve testbrief", "",
             "De heer/mevrouw (fictief)", "Testlaan 12", "9999 AA Voorbeeldstad", ""]
    lines += [f"{k}: {v}" for k, v in spec["meta"]] + ["", f"Onderwerp: {spec['subject']}", ""]
    lines += [l[3:] if l.startswith("## ") else l for l in spec["body"]]
    lines += ["", "Met vriendelijke groet,", "", spec["sender"], "",
              "Dit is een fictieve brief voor testdoeleinden (Dutch Letter Decoder). Geen echte gegevens."]
    return "\n".join(lines) + "\n"


# A two-page letter (front + back) for demoing multi-page support. Fictional.
TWO_PAGE = [
    {
        "id": "014_naheffing_p1",
        "sender": "Belastingkantoor Nederland (fictief)", "dept": "Postbus 9000 · 9999 BK Voorbeeldstad",
        "color": (0, 70, 140),
        "meta": [("Datum", "1 december 2026"), ("Aanslagnummer", "7781.40.112.H.66"), ("Tijdvak", "juli t/m sept 2026")],
        "subject": "Naheffingsaanslag omzetbelasting",
        "body": [
            "Geachte heer/mevrouw,", "",
            "U heeft de omzetbelasting over het derde kwartaal van 2026 niet op tijd",
            "betaald. Daarom ontvangt u deze naheffingsaanslag met een verzuimboete.", "",
            "   Na te betalen omzetbelasting: € 286,00",
            "   Verzuimboete: € 82,00",
            "   Totaal te betalen: € 368,00", "",
            "## Betaling",
            "Betaal het totaalbedrag vóór 31 januari 2027 op NL00 VOOR 0555 1212 00",
            "onder vermelding van het betalingskenmerk 7781 4011 2H66.", "",
            "Lees ook de achterkant van dit biljet.",
        ],
    },
    {
        "id": "014_naheffing_p2",
        "sender": "Belastingkantoor Nederland (fictief)", "dept": "Achterkant van het biljet · pagina 2 van 2",
        "color": (0, 70, 140),
        "meta": [("Aanslagnummer", "7781.40.112.H.66")],
        "subject": "Toelichting en uw rechten",
        "body": [
            "## Bent u het niet eens met deze aanslag?",
            "Dan kunt u bezwaar maken. Doe dit binnen zes weken na de datum van",
            "deze aanslag. Bezwaar maken kan via Mijn Belastingkantoor met DigiD.",
            "Uw bezwaar stelt de betaling niet uit.", "",
            "## Kunt u niet op tijd betalen?",
            "Vraag dan vóór de betaaldatum een betalingsregeling aan. Betaalt u niet",
            "op tijd, dan ontvangt u een aanmaning en komen er kosten bij.", "",
            "## Verzuimboete",
            "U krijgt een verzuimboete omdat u niet (op tijd) heeft betaald. Bent u",
            "het niet eens met de boete, dan kunt u ook daartegen bezwaar maken.",
        ],
    },
]


def demo(ids=("004", "003", "012"), width=2480):
    """High-resolution copies for screen recordings (no low-res warning in the app)."""
    out = Path(__file__).parent.parent / "samples" / "demo"
    out.mkdir(parents=True, exist_ok=True)
    for i, spec in enumerate(LETTERS):
        if spec["id"][:3] in ids:
            render(spec, out / f"{spec['id']}.jpg", seed=i + 1, width=width)
            print("✓ demo", spec["id"])
    for i, spec in enumerate(TWO_PAGE):
        render(spec, out / f"{spec['id']}.jpg", seed=40 + i, width=width)
        (out / f"{spec['id']}.txt").write_text(ground_truth_text(spec))
        print("✓ demo", spec["id"])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for i, spec in enumerate(LETTERS):
        folder = OUT / spec["id"]
        folder.mkdir(exist_ok=True)
        render(spec, folder / "letter.jpg", seed=i + 1)
        (folder / "ground_truth.txt").write_text(ground_truth_text(spec))
        exp = {"id": spec["id"], "sender": spec["sender"], **spec["expected"]}
        (folder / "expected.json").write_text(json.dumps(exp, indent=2, ensure_ascii=False))
        print("✓", spec["id"])


if __name__ == "__main__":
    import sys
    demo() if "--demo" in sys.argv else main()
