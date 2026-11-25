"""Testy logiki MVP (bez serwera HTTP): python3 -m unittest discover -s tests"""

import os
import sys
import tempfile
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import db  # noqa: E402


class MvpDbTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        db.init_db(self.path)
        self.conn = db.connect(self.path)
        self.tomorrow = (date.today() + timedelta(days=1)).isoformat()
        self.doctor = self.conn.execute(
            "SELECT id FROM doctors ORDER BY id LIMIT 1"
        ).fetchone()[0]
        self.other_doctor = self.conn.execute(
            "SELECT id FROM doctors ORDER BY id LIMIT 1 OFFSET 1"
        ).fetchone()[0]
        self.patient = self.conn.execute(
            "SELECT id FROM patients ORDER BY id LIMIT 1"
        ).fetchone()[0]
        self.patient2 = self.conn.execute(
            "SELECT id FROM patients ORDER BY id LIMIT 1 OFFSET 1"
        ).fetchone()[0]
        self.equipment = self.conn.execute(
            "SELECT id FROM equipment WHERE name = 'EKG'"
        ).fetchone()[0]

    def tearDown(self):
        self.conn.close()
        os.remove(self.path)

    def test_login(self):
        self.assertEqual(
            db.authenticate(self.conn, "rejestracja", "rejestracja123")["role"],
            "rejestracja",
        )
        self.assertIsNone(db.authenticate(self.conn, "rejestracja", "złe"))

    def test_free_slots_exclude_booked(self):
        self.assertIn("08:00", db.free_slots(self.conn, self.doctor, self.tomorrow))
        db.book_visit(self.conn, self.doctor, self.patient, self.tomorrow, "08:00")
        self.assertNotIn("08:00", db.free_slots(self.conn, self.doctor, self.tomorrow))

    def test_double_booking_rejected(self):
        db.book_visit(self.conn, self.doctor, self.patient, self.tomorrow, "09:00")
        with self.assertRaises(ValueError):
            db.book_visit(
                self.conn, self.doctor, self.patient2, self.tomorrow, "09:00"
            )

    def test_equipment_conflict_rejected(self):
        db.book_visit(
            self.conn,
            self.doctor,
            self.patient,
            self.tomorrow,
            "09:00",
            [self.equipment],
        )
        with self.assertRaises(ValueError):
            db.book_visit(
                self.conn,
                self.other_doctor,
                self.patient2,
                self.tomorrow,
                "09:00",
                [self.equipment],
            )
        # inny, niekolidujący termin jest w porządku
        db.book_visit(
            self.conn,
            self.other_doctor,
            self.patient2,
            self.tomorrow,
            "10:00",
            [self.equipment],
        )

    def test_equipment_free_between(self):
        start, end = db.slot_range(self.tomorrow, "11:00")
        before = {row["name"] for row in db.equipment_free_between(self.conn, start, end)}
        self.assertIn("EKG", before)
        db.book_visit(
            self.conn,
            self.doctor,
            self.patient,
            self.tomorrow,
            "11:00",
            [self.equipment],
        )
        after = {row["name"] for row in db.equipment_free_between(self.conn, start, end)}
        self.assertNotIn("EKG", after)

    def test_broken_equipment_cannot_be_booked(self):
        db.set_equipment_status(self.conn, self.equipment, "Uszkodzone")
        with self.assertRaises(ValueError):
            db.book_visit(
                self.conn,
                self.doctor,
                self.patient,
                self.tomorrow,
                "12:00",
                [self.equipment],
            )

    def test_finish_visit(self):
        visit_id = db.book_visit(
            self.conn, self.doctor, self.patient, self.tomorrow, "12:30"
        )
        self.assertTrue(db.finish_visit(self.conn, visit_id))
        self.assertFalse(db.finish_visit(self.conn, visit_id))
        visit = self.conn.execute(
            "SELECT status FROM visits WHERE id = ?", (visit_id,)
        ).fetchone()
        self.assertEqual(visit["status"], "odbyta")

    def test_duplicate_pesel_rejected(self):
        with self.assertRaises(ValueError):
            db.add_patient(self.conn, "Jan", "Kowalski", "80010112345")

    def test_book_with_unknown_patient_rejected(self):
        with self.assertRaises(ValueError):
            db.book_visit(self.conn, self.doctor, 9999, self.tomorrow, "13:00")


if __name__ == "__main__":
    unittest.main()
