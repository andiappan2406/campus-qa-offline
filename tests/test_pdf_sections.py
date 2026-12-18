import unittest

from app.pdf_engine import iter_pdf_sections


class TestPdfSections(unittest.TestCase):
    def test_splits_headings_and_carries_context_between_pages(self):
        first_page = "Overview of the handbook.\n1. Exam Attendance\nA minimum is required.\n2. Appeals"
        sections = list(iter_pdf_sections(first_page))
        self.assertEqual(sections, [
            (None, "Overview of the handbook."),
            ("Exam Attendance", "A minimum is required."),
            ("Appeals", ""),
        ])
        next_page = "Requests must be signed.\nLIBRARY ACCESS\nUse an ID card."
        self.assertEqual(list(iter_pdf_sections(next_page, sections[-1][0])), [
            ("Appeals", "Requests must be signed."),
            ("LIBRARY ACCESS", "Use an ID card."),
        ])

    def test_plain_text_stays_searchable(self):
        text = "The minimum is 75 percent.\nTalk to your advisor."
        self.assertEqual(list(iter_pdf_sections(text)), [
            (None, "The minimum is 75 percent. Talk to your advisor."),
        ])
