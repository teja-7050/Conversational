"""Create the demo PDFs for a fictional college. Replace them with your college's real documents.

Run with: ai-service/.venv/Scripts/python sample-pdfs/make_samples.py   (uses Windows' Nirmala UI font)
"""
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]

DOCS = {
    "fees-and-scholarships-te": ("డెమో ఇంజనీరింగ్ కాలేజ్ – ఫీజులు మరియు స్కాలర్‌షిప్‌లు", [
        ("ట్యూషన్ ఫీజు", """బీటెక్ మొదటి సంవత్సరం ట్యూషన్ ఫీజు సంవత్సరానికి 85,000 రూపాయలు. ఈ ఫీజు కన్వీనర్ కోటా విద్యార్థులకు వర్తిస్తుంది.
         మేనేజ్‌మెంట్ కోటా విద్యార్థులకు ట్యూషన్ ఫీజు సంవత్సరానికి 1,40,000 రూపాయలు. ట్యూషన్ ఫీజును రెండు వాయిదాలలో చెల్లించవచ్చు.
         మొదటి వాయిదాకు చివరి తేదీ 15-07-2027. రెండవ వాయిదాకు చివరి తేదీ 15-12-2027.
         ఆలస్యంగా ఫీజు చెల్లించే వారు రోజుకు 50 రూపాయల ఆలస్య రుసుము చెల్లించాలి."""),
        ("ఇతర ఫీజులు", """పరీక్ష ఫీజు ప్రతి సెమిస్టర్‌కు 1,200 రూపాయలు. లైబ్రరీ డిపాజిట్ 2,000 రూపాయలు, కోర్సు పూర్తయిన తర్వాత ఇది తిరిగి ఇవ్వబడుతుంది.
         బస్సు సౌకర్యం కావాలనుకునే విద్యార్థులు సంవత్సరానికి 24,000 రూపాయలు చెల్లించాలి."""),
        ("స్కాలర్‌షిప్‌లు", """ప్రతిభ ఆధారిత స్కాలర్‌షిప్ కింద ప్రతి బ్రాంచ్‌లో మొదటి 5 స్థానాలు పొందిన విద్యార్థులకు ట్యూషన్ ఫీజులో 25% రాయితీ లభిస్తుంది.
         ఈ స్కాలర్‌షిప్ కొనసాగాలంటే విద్యార్థి సీజీపీఏ 8.5 కంటే తగ్గకూడదు.
         స్కాలర్‌షిప్ దరఖాస్తులను సెప్టెంబర్ 30 లోపు అకడమిక్ కార్యాలయంలో సమర్పించాలి.
         కావలసిన పత్రాలు: ఆదాయ ధృవీకరణ పత్రం, కుల ధృవీకరణ పత్రం, ఆధార్ కార్డు మరియు మునుపటి మార్కుల జాబితా."""),
    ]),
    "hostel-and-library-rules-te": ("డెమో ఇంజనీరింగ్ కాలేజ్ – హాస్టల్ మరియు లైబ్రరీ నియమాలు", [
        ("హాస్టల్ ఫీజు మరియు గదులు", """హాస్టల్ ఫీజు సంవత్సరానికి 95,000 రూపాయలు, ఇందులో భోజనం ఖర్చు కూడా కలిసి ఉంటుంది.
         ప్రతి గదిలో 3 విద్యార్థులు ఉంటారు. బాలురకు, బాలికలకు వేర్వేరు హాస్టళ్లు ఉన్నాయి."""),
        ("హాస్టల్ సమయాలు", """విద్యార్థులు రాత్రి 9:00 గంటలలోపు హాస్టల్‌కు చేరుకోవాలి. రాత్రి 10:30 గంటల తర్వాత నిశ్శబ్దం పాటించాలి.
         సందర్శకులకు ఆదివారం ఉదయం 10:00 గంటల నుండి సాయంత్రం 5:00 గంటల వరకు మాత్రమే అనుమతి ఉంటుంది.
         సెలవుపై ఇంటికి వెళ్లాలంటే వార్డెన్ నుండి ముందుగా అనుమతి తీసుకోవాలి."""),
        ("లైబ్రరీ నియమాలు", """లైబ్రరీ సోమవారం నుండి శనివారం వరకు ఉదయం 8:30 గంటల నుండి రాత్రి 8:00 గంటల వరకు తెరిచి ఉంటుంది.
         ప్రతి విద్యార్థి ఒకేసారి 4 పుస్తకాలను 14 రోజుల పాటు తీసుకోవచ్చు. పుస్తకం ఆలస్యంగా తిరిగి ఇస్తే రోజుకు 2 రూపాయల జరిమానా ఉంటుంది.
         పుస్తకం పోగొట్టుకుంటే దాని ధరకు రెండింతలు చెల్లించాలి."""),
    ]),
    "academic-regulations-te": ("డెమో ఇంజనీరింగ్ కాలేజ్ – అకడమిక్ నియమాలు", [
        ("హాజరు", """సెమిస్టర్ పరీక్షలు రాయడానికి ప్రతి విద్యార్థికి కనీసం 75% హాజరు ఉండాలి.
         వైద్య కారణాలతో హాజరు 65% నుండి 75% మధ్య ఉన్న విద్యార్థులు వైద్య ధృవీకరణ పత్రం సమర్పించి, 1,000 రూపాయల కండోనేషన్ ఫీజు చెల్లించాలి.
         హాజరు 65% కంటే తక్కువ ఉన్న విద్యార్థులు అదే సెమిస్టర్‌ను మళ్లీ చదవాలి."""),
        ("పరీక్షలు", """ప్రతి సబ్జెక్టుకు 100 మార్కులు ఉంటాయి. ఇందులో అంతర్గత పరీక్షలకు 40 మార్కులు, సెమిస్టర్ పరీక్షకు 60 మార్కులు కేటాయించారు.
         ఉత్తీర్ణత కోసం మొత్తం మీద కనీసం 40 మార్కులు రావాలి. జవాబు పత్రం పునఃమూల్యాంకనం కోసం ప్రతి సబ్జెక్టుకు 750 రూపాయలు చెల్లించాలి.
         ఫలితాలు వెలువడిన 10 రోజుల లోపు పునఃమూల్యాంకనానికి దరఖాస్తు చేయాలి."""),
        ("తరగతి సమయాలు", """తరగతులు ఉదయం 9:30 గంటలకు ప్రారంభమై సాయంత్రం 4:00 గంటలకు ముగుస్తాయి. మధ్యాహ్న భోజన విరామం 12:30 గంటల నుండి 1:15 గంటల వరకు ఉంటుంది.
         క్యాంపస్‌లో ర్యాగింగ్ పూర్తిగా నిషేధం. ర్యాగింగ్‌కు పాల్పడిన విద్యార్థులను కళాశాల నుండి సస్పెండ్ చేస్తారు."""),
    ]),
    "admissions-and-placements-en": ("Demo Engineering College – Admissions and Placements", [
        ("Admissions", """Admission to the B.Tech programme is based on the state engineering entrance examination rank.
         Seventy percent of the seats are filled through the convener quota and thirty percent through the management quota.
         The college offers 180 seats in CSE, 120 seats in CSE (AI & ML) and 60 seats in ECE.
         Applicants must have at least 45% marks in Mathematics, Physics and Chemistry in their qualifying examination."""),
        ("Placements", """The placement cell registers students at the start of the sixth semester. A student needs a CGPA of at least 7.0
         and no active backlogs to register for campus placements. In the sample year 2026, 312 students received offers and the highest
         package was 18 lakh rupees per year. Every student must complete an internship of at least 8 weeks before the final semester."""),
    ]),
}

CSS = """@page{size:A4;margin:22mm} body{font-family:'Nirmala UI',sans-serif;font-size:12.5pt;line-height:1.7}
h1{font-size:19pt} h2{font-size:15pt} section{break-after:page} section:last-child{break-after:auto}
.note{color:#555;font-size:10pt}"""


def main() -> None:
    browser = next((b for b in BROWSERS if Path(b).exists()), None)
    if not browser:
        raise SystemExit("Microsoft Edge or Google Chrome is needed to create the PDFs.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        for name, (title, sections) in DOCS.items():
            body = "".join(f"<section><h1>{title}</h1><p class=note>Sample document for a fictional college.</p>"
                           f"<h2>{heading}.</h2><p>{text}</p></section>" for heading, text in sections)
            page = Path(temp) / f"{name}.html"
            page.write_text(f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}", encoding="utf-8")
            subprocess.run([browser, "--headless", "--disable-gpu", f"--user-data-dir={temp}/profile",
                            "--no-pdf-header-footer", f"--print-to-pdf={HERE / name}.pdf", page.as_uri()],
                           check=True, capture_output=True, timeout=90)
            print("Created", f"{name}.pdf")


if __name__ == "__main__":
    main()
