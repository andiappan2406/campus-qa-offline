"""Compare PDF chunking in isolated local runs. Install reportlab to generate the test PDFs."""

import argparse
import io
import json
import os
import random
import resource
import statistics
import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path

# Fictional policies used only for this comparison.
POLICIES = {
    "circulation": [
        ("GUEST READER PASSES", "The fee is Rs. 80 per day. Bring a photo identity card to the reception desk. Applications must be complete before issuing a temporary card."),
        ("2. Faculty Book Loans", "The maximum is 12 books. The standard return period is 42 days, and renewals depend on the reservation queue. The circulation desk records every change."),
        ("3. Interlibrary Loan Requests", "The form is sent to the resource sharing desk. The usual response time is five working days. Keep the reference number to allow tracking."),
        ("DIGITAL ARCHIVE ACCESS", "The archive can be accessed from Terminal 7. The supervisor assigns times on a first-come basis. Personal storage devices are prohibited."),
    ],
    "transport": [
        ("EVENING SHUTTLE", "The final departure is at 8:45 PM. On Fridays the boarding point is Gate C. Drivers log each departure before leaving campus."),
        ("2. Weekend Shuttle", "The final departure is at 6:15 PM. Tickets are sold at Gate A. The supervisor checks the vehicle schedule each weekend."),
        ("BICYCLE STORAGE", "The monthly fee is Rs. 120. Locks are the responsibility of the owner. The security office issues a numbered permit upon payment."),
        ("4. Campus Parking Appeals", "Submit an appeal to the mobility office within 10 working days. Applications are reviewed twice per week. Attach the original notice."),
    ],
    "laboratories": [
        ("CHEMISTRY LAB SAFETY", "The emergency assembly point is Courtyard East. Gloves must be removed before leaving the room. Report broken containers to the instructor."),
        ("2. Electronics Lab Safety", "The emergency assembly point is Courtyard West. Leave power supplies switched off and report loose connectors before leaving the room."),
        ("EQUIPMENT LOAN RENEWALS", "The renewal period is 48 hours. Submit the request before the original due time. Renewals depend on availability and technician approval."),
        ("4. Workshop Tool Returns", "Late returns incur a charge of Rs. 40 per day. The technician inspects every item before marking it returned. Keep the signed receipt."),
    ],
    "housing": [
        ("HOSTEL VISITOR PERMITS", "The permit is valid for four hours. The resident must sign the entry register. Reception can check the permit number by telephone."),
        ("2. Overnight Visitor Permits", "The permit requires approval from the residence warden. Submit the request two days in advance. The approved permit is valid for one night."),
        ("LAUNDRY ROOM BOOKINGS", "The booking window opens at 7:00 AM. The limit is two appointments per week. Cancel appointments through the common desk."),
        ("4. Residence Quiet Hours", "Quiet hours begin at 10:30 PM. Common areas follow the same rule. Contact the duty coordinator to report a recurring issue."),
    ],
}

# Each answerable case identifies the document and a concrete fact in the cited passage.
CASES = [
    ("What is the fee for guest reader passes?", "circulation", "Rs. 80 per day"),
    ("What is the maximum for faculty book loans?", "circulation", "12 books"),
    ("What is the return period for faculty book loans?", "circulation", "42 days"),
    ("What is the response time for interlibrary loan requests?", "circulation", "five working days"),
    ("Which terminal can access the digital archive?", "circulation", "Terminal 7"),
    ("What is the final departure for the evening shuttle?", "transport", "8:45 PM"),
    ("What is the final departure for the weekend shuttle?", "transport", "6:15 PM"),
    ("What is the fee for bicycle storage?", "transport", "Rs. 120"),
    ("Where do I submit campus parking appeals?", "transport", "mobility office"),
    ("Where is the emergency assembly point for chemistry lab safety?", "laboratories", "Courtyard East"),
    ("Where is the emergency assembly point for electronics lab safety?", "laboratories", "Courtyard West"),
    ("What is the renewal period for equipment loan renewals?", "laboratories", "48 hours"),
    ("What is the late charge for workshop tool returns?", "laboratories", "Rs. 40 per day"),
    ("How long is the hostel visitor permit valid?", "housing", "four hours"),
    ("Who must approve overnight visitor permits?", "housing", "residence warden"),
    ("When does the booking window open for laundry room bookings?", "housing", "7:00 AM"),
    ("When do residence quiet hours begin?", "housing", "10:30 PM"),
    ("What is the weekend shuttle timetable on Christmas Day?", None, None),
    ("What is the hostel visitor permits policy for international exchange guests?", None, None),
    ("What is the chemistry lab safety procedure for a radioactive spill?", None, None),
    ("What is the guest reader passes monthly discount?", None, None),
]


def make_pdf(sections):
    from reportlab.pdfgen.canvas import Canvas

    buffer = io.BytesIO()
    pdf = Canvas(buffer)
    text = pdf.beginText(50, 775)
    for heading, body in sections:
        text.textLine(heading)
        for line in textwrap.wrap(body, 86):
            text.textLine(line)
        text.textLine("")
    pdf.drawText(text)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def worker(mode, output):
    from app import main
    from app.models import AskRequest
    from app.pdf_engine import PdfDatabaseEngine

    main.retriever.model.encode(["warm up"])
    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        engine = PdfDatabaseEngine(
            storage_dir=str(folder), registry_path=str(folder / "registry.json"),
            section_aware=mode == "section",
        )
        for name, sections in POLICIES.items():
            engine.ingest_pdf(make_pdf(sections), f"{name}.pdf", main.retriever)
    build_ms = (time.perf_counter() - start) * 1000
    documents = {doc["id"]: doc for doc in main.retriever.documents}
    last_results = {}
    latencies = []
    for trial in range(6):
        order = list(range(len(CASES)))
        random.Random(trial).shuffle(order)
        for i in order:
            question, filename, expected = CASES[i]
            main.cache.clear()
            started = time.perf_counter()
            result = main.ask(AskRequest(question=question, use_llm=False))
            elapsed_ms = (time.perf_counter() - started) * 1000
            if trial:
                latencies.append(elapsed_ms)

            def relevant(record_id, snippet):
                metadata = documents.get(record_id, {}).get("pdf_metadata", {})
                return metadata.get("filename") == f"{filename}.pdf" and expected.casefold() in snippet.casefold()

            if expected:
                ranked = main.retriever.search(question, top_k=6)
                first_rank = next((
                    rank for rank, candidate in enumerate(ranked, 1)
                    if relevant(candidate["record_id"], candidate["snippet"])
                ), None)
                passed = expected.casefold() in result.answer.casefold() and any(
                    relevant(source.record_id, source.snippet) for source in result.sources
                )
            else:
                first_rank = None
                passed = not result.sources and result.confidence == 0.0

            last_results[i] = {
                "question": question, "expected_file": filename, "expected_text": expected,
                "passed": passed, "first_relevant_rank_at_6": first_rank, "answer": result.answer,
                "sources": [source.record_id for source in result.sources],
            }

    results = [last_results[i] for i in range(len(CASES))]
    report = {
        "mode": mode,
        "pdf_chunks": sum(bool(doc.get("pdf_metadata")) for doc in documents.values()),
        "pdf_ingest_ms": round(build_ms, 1),
        "answerable_passed": sum(case["passed"] for case in results if case["expected_text"]),
        "answerable_total": sum(bool(case["expected_text"]) for case in results),
        "expected_passage_hits_at_1": sum(case["first_relevant_rank_at_6"] == 1 for case in results),
        "expected_passage_hits_at_6": sum(case["first_relevant_rank_at_6"] is not None for case in results),
        "correct_refusals": sum(case["passed"] for case in results if not case["expected_text"]),
        "refusal_total": sum(case["expected_text"] is None for case in results),
        "median_uncached_ms": round(statistics.median(latencies), 2),
        "p95_uncached_ms": round(statistics.quantiles(latencies, n=20)[-1], 2),
        "peak_process_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "cases": results,
    }
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("docs/pdf-retrieval-comparison.json"))
    parser.add_argument("--mode", choices=["flat", "section"], help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.mode:
        worker(args.mode, args.output)
        return
    with tempfile.TemporaryDirectory() as temp:
        report = {}
        for mode in ("flat", "section"):
            output = Path(temp) / f"{mode}.json"
            subprocess.run([
                sys.executable, "-m", "scripts.compare_pdf_retrieval", "--mode", mode,
                "--output", str(output),
            ], check=True, env={**os.environ, "HF_HUB_OFFLINE": "1"})
            report[mode] = json.loads(output.read_text())
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for mode, stats in report.items():
        print(mode, {key: val for key, val in stats.items() if key not in {"mode", "cases"}})


if __name__ == "__main__":
    main()
