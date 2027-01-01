"""Create the KMIT knowledge-base PDFs from facts published on kmit.in.

The facts were collected on 1 January 2027: the home page from the Internet Archive's copy of 17 October 2026, the
other pages from a search engine's index of kmit.in, because the site itself could not be reached. Check them against
kmit.in before relying on them, edit DOCS, and run:
ai-service/.venv/Scripts/python kmit-pdfs/make_pdfs.py
"""
import html
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]

# file name: (title, [(heading, source page, paragraphs)])
DOCS = {
    "kmit-about-and-contact": ("KMIT: about the college and contact details", [
        ("About KMIT", "kmit.in", """Keshav Memorial Institute of Technology (KMIT) is an engineering college in Hyderabad, Telangana. It was established in the year 2007.
KMIT is an autonomous institution, accredited by NAAC with 'A' grade. It is approved by the All India Council for Technical Education (AICTE), New Delhi, affiliated to Jawaharlal Nehru Technological University Hyderabad (JNTUH), and recognised by the Government of Telangana.
KMIT is sponsored by the Keshav Memorial Education Society (KMES), which has run educational institutions in Hyderabad for the past 75 years. It is co-promoted and powered by Genesis Solutions Pvt. Ltd."""),
        ("Location and how to reach", "kmit.in", """The address of KMIT is 3-5-1026, Narayanaguda, Hyderabad - 500029, Telangana, India.
The campus is in the heart of the city. A metro station and a bus stop are situated very close to the college, so every part of Hyderabad is easily connected."""),
        ("Contact details", "kmit.in", """The phone number of KMIT is 040-23261407.
The general email address is info@kmit.in. The principal's email address is principal@kmit.in. The Internal Quality Assurance Cell email address is iqac@kmit.in.
The college website is kmit.in. The website also has a grievance redressal form for students, faculty and parents."""),
        ("Departments", "kmit.in", """KMIT has these engineering departments: Computer Science and Engineering (CSE), CSE (Artificial Intelligence and Machine Learning), also called CSM, CSE (Data Science), also called CSD, and Information Technology (IT). There is also a Humanities and Sciences (H&S) department.
The CSE and IT departments were established in 2007. The CSE (AI & ML) department started in the academic year 2020. The CSE (Data Science) department started in the academic year 2020-21."""),
    ]),
    "kmit-admissions-and-fees": ("KMIT: B.Tech admissions, fees and scholarships", [
        ("How seats are filled", "kmit.in/admissions/admission-procedure.php", """The EAPCET code of the college is KMIT.
70% of the B.Tech seats are allotted based on merit in EAPCET, the state entrance examination. This is the convener quota. 30% of the seats are for management and NRI candidates.
Diploma holders can join directly in the second year of B.Tech through ECET. This is the lateral entry scheme. Lateral entry seats are up to 20% of the intake, based on merit in ECET."""),
        ("Courses and seats", "kmit.in/admissions/coursesoffered.php", """According to the courses offered page, the total B.Tech intake in Computer Science and Engineering (CSE) is 540 seats. The total intake in CSE (AI & ML), called CSM, is 300 seats. These totals include both convener seats and management or NRI seats."""),
        ("Tuition fee", "kmit.in/admissions/admission-procedure.php", """For students admitted in 2025-26, the B.Tech tuition fee is 1,29,200 rupees per year. The tuition fee is the same in each of the four years.
In addition there is a special fee of 5,500 rupees in the first year and 2,500 rupees in each later year, and an NBA fee of 3,000 rupees per year.
The management quota or NRI fee is not stated in this document. Please ask the college office."""),
        ("Admission fee for 2026-27", "kmit.in/assets/EAPCET-2026-Documents.pdf", """For students joining B.Tech first year or second year in 2026-27, the admission fee at the time of reporting is 5,500 rupees for CSM and 8,500 rupees for CSE. The student must come to the college in person for admission."""),
        ("Documents needed for admission", "kmit.in/assets/EAPCET-2026-Documents.pdf", """Students reporting for B.Tech admission must bring these documents: passport size photos, the EAPCET or ECET joining report, the provisional allotment order, the hall ticket, the rank card, and the certificate receipt from the CET convener.
They must also bring the SSC marks memo, the Intermediate or Diploma marks memo, the bonafide and conduct certificates, the original transfer certificate (TC) and the Aadhaar card.
Where they apply, students also bring the migration certificate, gap certificate, community or caste certificate, income certificate, and EWS or PHC certificate. The original transfer certificate must be submitted with two sets of photocopies."""),
        ("Scholarships", "kmit.in/academics/scholarships.php", """KMIT supports government sanctioned scholarships for all eligible first-year students.
Eligible students submit the completed scholarship application with all relevant details and a personal statement. Other applicants may be considered after scrutiny of their application by the scholarship recommendation committee of KMIT."""),
    ]),
    "kmit-campus-and-facilities": ("KMIT: library, sports and student life", [
        ("Library", "kmit.in/infrastructure/aboutLib.php", """The KMIT central library is called KMIT Granthalaya. It has 19,430 books, 4,315 titles and 73 print journals covering engineering and other subjects. For CSE alone there are 10,171 volumes and 27 journals. The library also has a digital library section.
The library opening hours are not stated in this document."""),
        ("Sports facilities", "kmit.in/infrastructure/sportsfacilities.php", """KMIT has rooms for chess, carroms and table tennis above the auditorium. A badminton court of professional standard is behind Block B. There is a large football field, and a volleyball field next to the basketball court.
Coaching is given in the evenings, and tournaments are held within the college."""),
        ("Auditorium", "kmit.in", """The main auditorium of KMIT is the Sardar Vallabhai Patel Auditorium. There is also a mini auditorium, which is used for workshops and events."""),
        ("Clubs and student activities", "kmit.in", """The Student Council and the clubs under it run the extracurricular activities at KMIT. The clubs include Vachan, the speakers' club, and Abhinaya, the drama club. kMITRA is the student magazine and events group.
The NSS committee organises activities such as blood donation camps. Students also take part in Street Cause."""),
        ("Special programmes", "kmit.in", """Finishing School is a comprehensive training programme for final year students. Project School gives students practical, real-world experience by working on industry-relevant projects.
BEC is the Business English Certificate, for which KMIT gives coaching. Tessellator is KMIT's learning management system and is based on Moodle.
The Imagineering School is run by the KMTES Innovation Centre of KMIT, NGIT and KMEC in collaboration with T-Hub Telangana."""),
        ("Achievements", "kmit.in", """Team ASHTOJ of KMIT won the Smart India Hackathon (SIH) 2025 grand finale.
KMIT has been number 1 across India in SWAYAM NPTEL for two years in a row, according to the college website."""),
    ]),
    "kmit-placements-and-exams": ("KMIT: placements and examinations", [
        ("Placements in 2026", "kmit.in", """The Training and Placement cell supports the placement of students. These are individual offers announced on the KMIT website in 2026. They are not the average package.
The highest package in this list is 80 lakh rupees per year at Amazon, announced on 31-07-2026 for 1 student. 1 student was selected by Google with 58 lakh rupees per year on 24-07-2026. 1 student was selected by Microsoft with 54 lakh rupees per year on 16-07-2026. 1 student was selected by Amazon with 46.38 lakh rupees per year on 08-07-2026."""),
        ("More placement offers in 2026", "kmit.in", """4 students were selected by Salesforce with a package of 46 lakh rupees per year. 2 students were selected by F5 with 22.5 lakh rupees per year. 4 students were selected by Nasuni with 22 lakh rupees per year. 1 student was selected by Juspay with 21 lakh rupees per year.
6 students were selected by Vivnovation with 20 lakh rupees per year. 1 student was selected by AT&T with 19 lakh rupees per year. 1 student was selected by Silicon Labs with 17.5 lakh rupees per year.
The average package and the total number of students placed are not stated in this document."""),
        ("International placement", "kmit.in", """A KMIT Information Technology student of the 2023 batch received an international offer from Amazon in Dublin with a package of 154,300 euros, about 1.2 crore rupees per year."""),
        ("Regulations and evaluation", "kmit.in/academics/regulations.php", """KMIT is autonomous and has its own academic regulations. Students who joined B.Tech in 2024-25 follow the KR24 regulations. The earlier regulations are KR23.
Each academic year has two semesters. Each semester has a minimum of seventeen weeks of instruction. Evaluation has two parts: Continuous Internal Evaluation (CIE) and the Semester End Examination (SEE).
The attendance rules and the pass marks are in the KR24 regulations document on the KMIT website. They are not stated in this document."""),
        ("Examination notices", "kmit.in", """Examination timetables, results and fee notifications are published on the KMIT website under Examinations. The timetables of the B.Tech second year first semester MID-1 examinations of October 2026 were published on 23-09-2026."""),
    ]),
}

CSS = """@page{size:A4;margin:22mm} body{font-family:'Segoe UI',Arial,sans-serif;font-size:12pt;line-height:1.6}
h1{font-size:19pt;color:#0f4c5c} h2{font-size:14pt} section{break-after:page} section:last-child{break-after:auto}
.note{color:#555;font-size:10pt}"""


def main() -> None:
    browser = next((b for b in BROWSERS if Path(b).exists()), None)
    if not browser:
        raise SystemExit("Microsoft Edge or Google Chrome is needed to create the PDFs.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        for name, (title, sections) in DOCS.items():
            body = "".join(
                f"<section><h1>{html.escape(title)}</h1><p class=note>Source: {source}. Collected on 01-01-2027.</p><h2>{html.escape(heading)}.</h2>"
                + "".join(f"<p>{html.escape(p)}</p>" for p in text.splitlines()) + "</section>" for heading, source, text in sections)
            page = Path(temp) / f"{name}.html"
            page.write_text(f"<!doctype html><meta charset=utf-8><title>{html.escape(title)}</title><style>{CSS}</style>{body}", encoding="utf-8")
            subprocess.run([browser, "--headless", "--disable-gpu", f"--user-data-dir={temp}/profile",
                            "--no-pdf-header-footer", f"--print-to-pdf={HERE / name}.pdf", page.as_uri()],
                           check=True, capture_output=True, timeout=90)
            print("Created", f"{name}.pdf")


if __name__ == "__main__":
    main()
