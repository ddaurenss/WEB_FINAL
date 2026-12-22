import re
import unittest
from datetime import UTC, datetime
from types import SimpleNamespace

from certificate_pdf import render_certificate


class CertificatePDFTests(unittest.TestCase):
    def test_embedded_unicode_font_and_valid_cross_reference(self):
        certificate = SimpleNamespace(
            student_name='Дарен Сартов', course_title='Основы веб-разработки',
            code='WEB-1234', issued_at=datetime(2026, 12, 22, tzinfo=UTC),
        )
        pdf = render_certificate(certificate)
        self.assertTrue(pdf.startswith(b'%PDF-1.7'))
        self.assertIn(b'/FontFile2', pdf)
        self.assertIn(b'/ToUnicode', pdf)
        self.assertIn(b'<0414>', pdf)
        xref = int(re.search(rb'startxref\n(\d+)', pdf).group(1))
        self.assertEqual(pdf[xref:xref + 4], b'xref')
        entries = pdf[xref:].splitlines()[3:12]
        for number, entry in enumerate(entries, 1):
            offset = int(entry[:10])
            self.assertTrue(pdf[offset:].startswith(f'{number} 0 obj'.encode()))


if __name__ == '__main__':
    unittest.main()
