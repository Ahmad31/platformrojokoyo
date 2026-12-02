import unittest
from datetime import date
from types import SimpleNamespace

from app.main import (
    analisis_kelengkapan_lahan,
    hitung_total_anggaran,
    buat_rencana_jadam,
    hitung_rekomendasi_stok_jadam,
    hitung_kebutuhan_produksi_jadam,
    hitung_program_dasar_jadam,
    hitung_estimasi_referensi_jadam,
    susun_rekomendasi_jadwal,
    tugas_jadam_dari_rencana,
    status_tugas_proyek,
    jadwalkan_tugas_awal_proyek,
)
from app.master_data import CROPS, JADAM_KALIBRASI_TANAMAN, JADAM_MASTER


class TaskScheduleStatusTests(unittest.TestCase):
    def test_task_before_project_start_needs_rescheduling_not_overdue(self):
        project = SimpleNamespace(tanggal_mulai=date(2026, 12, 1))
        task = SimpleNamespace(tanggal=date(2026, 11, 29), selesai=False)
        self.assertEqual(
            status_tugas_proyek(task, project, date(2026, 12, 1)),
            "perlu_penjadwalan_ulang",
        )

    def test_task_after_project_start_can_be_overdue(self):
        project = SimpleNamespace(tanggal_mulai=date(2026, 12, 1))
        task = SimpleNamespace(tanggal=date(2026, 12, 2), selesai=False)
        self.assertEqual(
            status_tugas_proyek(task, project, date(2026, 12, 3)),
            "terlambat",
        )

    def test_completed_task_keeps_completed_status(self):
        project = SimpleNamespace(tanggal_mulai=date(2026, 12, 1))
        task = SimpleNamespace(tanggal=date(2026, 11, 29), selesai=True)
        self.assertEqual(
            status_tugas_proyek(task, project, date(2026, 12, 3)),
            "selesai",
        )

    def test_early_jadam_monitoring_and_land_preparation_are_rescheduled(self):
        project = SimpleNamespace(tanggal_mulai=date(2026, 12, 1))
        monitoring = SimpleNamespace(
            fase="Pemantauan kebutuhan JADAM", tanggal=date(2026, 11, 29),
            selesai=False, urutan=10,
        )
        preparation = SimpleNamespace(
            fase="Persiapan lahan", tanggal=date(2026, 12, 1),
            selesai=False, urutan=0,
        )
        self.assertTrue(jadwalkan_tugas_awal_proyek([preparation, monitoring], project))
        self.assertEqual(monitoring.tanggal, date(2026, 12, 1))
        self.assertEqual(preparation.tanggal, date(2026, 12, 2))
        self.assertFalse(jadwalkan_tugas_awal_proyek([preparation, monitoring], project))

    def test_monitoring_on_start_day_moves_land_preparation_to_next_day(self):
        project = SimpleNamespace(tanggal_mulai=date(2026, 12, 1))
        monitoring = SimpleNamespace(
            fase="Pemantauan kebutuhan JADAM", tanggal=date(2026, 12, 1),
            selesai=False, urutan=10,
        )
        preparation = SimpleNamespace(
            fase="Persiapan lahan", tanggal=date(2026, 12, 1),
            selesai=False, urutan=0,
        )
        self.assertTrue(jadwalkan_tugas_awal_proyek([preparation, monitoring], project))
        self.assertEqual(monitoring.tanggal, date(2026, 12, 1))
        self.assertEqual(preparation.tanggal, date(2026, 12, 2))
        self.assertFalse(jadwalkan_tugas_awal_proyek([preparation, monitoring], project))

    def test_rescheduling_does_not_change_completed_history(self):
        project = SimpleNamespace(tanggal_mulai=date(2026, 12, 1))
        completed = SimpleNamespace(
            fase="Pemantauan kebutuhan JADAM", tanggal=date(2026, 11, 29),
            selesai=True, urutan=1,
        )
        self.assertFalse(jadwalkan_tugas_awal_proyek([completed], project))
        self.assertEqual(completed.tanggal, date(2026, 11, 29))


class JadamPlannerTests(unittest.TestCase):
    def setUp(self):
        self.project = SimpleNamespace(
            nama="Uji Cabai",
            nama_tanaman="cabai_rawit",
            luas_m2=100,
            tanggal_mulai=date(2026, 12, 1),
        )
        self.crop = {"nama": "Cabai rawit"}
        self.profile = {
            "JMS": {
                "nama": "JADAM Microorganism Solution",
                "fungsi": "Kultur mikroorganisme",
                "kategori": "biologi",
                "batch_acuan_liter": 500,
                "bahan_resep": [
                    {"bahan": "Air", "jumlah": 500, "satuan": "liter"},
                    {"bahan": "Pati", "jumlah": 0.5, "satuan": "kg"},
                ],
                "status_resep": "referensi",
                "rasio_konsentrat_air": {
                    "bagian_konsentrat": 1,
                    "bagian_air": 20,
                    "status": "tervalidasi",
                },
                "waktu_proses_hari_min": 1,
                "waktu_proses_hari_max": 2,
                "umur_simpan_hari": None,
                "indikator_kesiapan": [],
                "penyimpanan": "Catat kondisi",
                "apd": "Kebersihan",
                "sumber_referensi": [],
            }
        }
        self.calibration = {
            "cabai_rawit": {
                "volume_larutan_liter_per_ha": 1000,
                "metode_kalibrasi": "Kalibrasi alat",
                "aplikasi": {
                    "JMS": {
                        "hari_pertama": 20,
                        "ulang_hari": 0,
                        "hari_terakhir": 20,
                        "mode": "terjadwal",
                    }
                },
            }
        }

    def test_recommended_crop_dates_are_derived_from_master(self):
        crop = CROPS["cabai_rawit"]
        schedule = susun_rekomendasi_jadwal(crop, date(2027, 1, 1))
        self.assertEqual(schedule["tanggal_mulai_persiapan"], "2027-01-01")
        self.assertEqual(schedule["tanggal_semai"], "2027-01-06")
        self.assertEqual(schedule["tanggal_pindah_tanam"], "2027-01-31")
        self.assertEqual(schedule["metode_tanam"], "semai")

    def test_direct_sowing_has_no_seedling_or_transplant_date(self):
        schedule = susun_rekomendasi_jadwal(CROPS["kangkung"], date(2027, 1, 1))
        self.assertIsNone(schedule["tanggal_semai"])
        self.assertIsNone(schedule["tanggal_pindah_tanam"])
        self.assertEqual(schedule["tanggal_tanam"], "2027-01-15")

    def test_land_context_marks_missing_measurements_without_inventing_values(self):
        result = analisis_kelengkapan_lahan({"lokasi": "Desa A", "ph_tanah": None}, "milik_sendiri")
        self.assertEqual(result["status"], "data_awal")
        self.assertIn("Lokasi lahan", result["data_tersedia"])
        self.assertIn("pH tanah hasil pengukuran", result["data_opsional_belum_tersedia"])
        self.assertIn("tidak menyimpulkan pH", result["catatan"])

    def test_production_rule_uses_forecast_stock_target_and_batch_rounding(self):
        result = hitung_kebutuhan_produksi_jadam(
            kebutuhan_terukur=18, stok_siap=5, pasokan_mendatang=3,
            target_stok=10, safety_stock=2, batch_size=5,
            lead_time_hari=4, buffer_hari=1,
            tanggal_kebutuhan=date(2027, 1, 20), hari_ini=date(2027, 1, 1),
        )
        self.assertEqual(result["target_plus_cadangan_liter"], 20)
        self.assertEqual(result["tersedia_proyeksi_liter"], 8)
        self.assertEqual(result["kekurangan_liter"], 12)
        self.assertEqual(result["jumlah_batch_disarankan"], 3)
        self.assertEqual(result["volume_produksi_disarankan_liter"], 15)
        self.assertEqual(result["tanggal_mulai_produksi"], "2027-01-15")
        self.assertEqual(result["tanggal_target_siap"], "2027-01-20")

    def test_conditional_inputs_are_not_turned_into_forecast_without_stock_policy(self):
        result = hitung_kebutuhan_produksi_jadam(
            kebutuhan_terukur=0, stok_siap=0, pasokan_mendatang=0,
            target_stok=0, safety_stock=0, batch_size=10,
            lead_time_hari=3, buffer_hari=1,
            tanggal_kebutuhan=None, hari_ini=date(2027, 1, 1),
        )
        self.assertEqual(result["kekurangan_liter"], 0)
        self.assertIsNone(result["jumlah_batch_disarankan"])
        self.assertIsNone(result["tanggal_target_siap"])

    def test_overdue_production_need_gets_a_future_ready_date(self):
        result = hitung_kebutuhan_produksi_jadam(
            kebutuhan_terukur=8, stok_siap=0, pasokan_mendatang=0,
            target_stok=0, safety_stock=0, batch_size=4,
            lead_time_hari=3, buffer_hari=2,
            tanggal_kebutuhan=date(2026, 12, 1), hari_ini=date(2026, 12, 5),
        )
        self.assertEqual(result["tanggal_mulai_produksi"], "2026-12-05")
        self.assertEqual(result["tanggal_target_siap"], "2026-12-10")

    def test_production_rule_does_not_guess_batch_size_or_lead_time(self):
        result = hitung_kebutuhan_produksi_jadam(
            kebutuhan_terukur=12, stok_siap=0, pasokan_mendatang=0,
            target_stok=0, safety_stock=0, batch_size=None,
            lead_time_hari=None, buffer_hari=1,
            tanggal_kebutuhan=date(2027, 1, 20), hari_ini=date(2027, 1, 1),
        )
        self.assertEqual(result["kekurangan_liter"], 12)
        self.assertIsNone(result["jumlah_batch_disarankan"])
        self.assertIsNone(result["tanggal_mulai_produksi"])

    def test_calculates_area_dilution_and_recipe_scale(self):
        plan = buat_rencana_jadam(self.project, self.crop, self.profile, self.calibration)
        item = plan["input"][0]
        self.assertEqual(item["volume_larutan_per_aplikasi_liter"], 10)
        self.assertAlmostEqual(item["konsentrat_per_aplikasi_liter"], 10 / 21, places=2)
        self.assertAlmostEqual(item["total_konsentrat_terjadwal_liter"], 10 / 21, places=2)
        self.assertIsNotNone(item["bahan_produksi_estimasi"])
        self.assertEqual(item["jumlah_batch_penuh"], 1)
        self.assertEqual(item["volume_produksi_batch_penuh_liter"], 500)
        self.assertAlmostEqual(item["potensi_sisa_batch_liter"], 500 - 10 / 21, places=2)
        self.assertEqual(item["tanggal_mulai_produksi"], "2026-12-19")
        self.assertEqual(item["tanggal_mulai_produksi_terakhir"], "2026-12-20")

    def test_unvalidated_dilution_does_not_produce_exact_quantity(self):
        self.profile["JMS"]["rasio_konsentrat_air"]["status"] = "contoh_master_perlu_validasi"
        plan = buat_rencana_jadam(self.project, self.crop, self.profile, self.calibration)
        item = plan["input"][0]
        self.assertIsNone(item["konsentrat_per_aplikasi_liter"])
        self.assertIsNone(item["bahan_produksi_estimasi"])


    def test_phase_specific_calibration_is_summed(self):
        self.calibration["cabai_rawit"]["aplikasi"]["JMS"] = {
            "fases": [
                {
                    "fase": "Vegetatif",
                    "hari_pertama": 20,
                    "ulang_hari": 10,
                    "hari_terakhir": 40,
                    "mode": "terjadwal",
                    "volume_larutan_liter_per_ha": 1000,
                },
                {
                    "fase": "Generatif",
                    "hari_pertama": 50,
                    "ulang_hari": 10,
                    "hari_terakhir": 70,
                    "mode": "terjadwal",
                    "volume_larutan_liter_per_ha": 2000,
                },
            ]
        }
        plan = buat_rencana_jadam(self.project, self.crop, self.profile, self.calibration)
        item = plan["input"][0]
        # 100 m2 = 0.01 ha: vegetatif 3 x 10 L; generatif 3 x 20 L.
        self.assertEqual(item["jumlah_aplikasi_terjadwal"], 6)
        self.assertEqual(item["estimasi_total_larutan_liter"], 90)
        self.assertAlmostEqual(item["total_konsentrat_terjadwal_liter"], 90 / 21, places=2)
        self.assertEqual(len(item["detail_fase"]), 2)
        self.assertEqual(item["detail_fase"][1]["fase"], "Generatif")


    def test_seedling_does_not_require_jms_and_root_treatment_is_optional(self):
        for crop_key in ("cabai_rawit", "tomat"):
            crop = CROPS[crop_key]
            semai = next(x for x in crop["langkah"] if x[1] == "Semai")
            pindah = next(x for x in crop["langkah"] if x[1] == "Pindah tanam")
            self.assertNotIn("JMS", semai[2].upper())
            self.assertIn("opsional", pindah[2].lower())

            jms = JADAM_KALIBRASI_TANAMAN[crop_key]["aplikasi"]["JMS"]
            self.assertGreaterEqual(len(jms["fases"]), 3)
            self.assertEqual(jms["fases"][0]["hari_pertama"], 0)
            self.assertEqual(jms["fases"][0]["mode"], "berdasarkan_pengamatan")
            self.assertEqual(jms["fases"][-1]["hari_pertama"], 30)
            self.assertEqual(jms["fases"][-1]["mode"], "berdasarkan_pengamatan")

    def test_crop_work_steps_do_not_schedule_universal_jadam_sprays(self):
        for crop in CROPS.values():
            for step in crop["langkah"]:
                fase, tugas = step[1], step[2]
                self.assertNotIn("JLF 1:20", fase + " " + tugas)
                self.assertNotIn("Siram JLF 1:20", fase)
                self.assertNotIn("Semprot JS + JHS + JWA", fase)
                self.assertNotIn("interval 7-10 hari", tugas)
            semai_steps = [x for x in crop["langkah"] if x[1].lower() == "semai"]
            for step in semai_steps:
                self.assertNotIn("JMS", step[2].upper())

    def test_jadam_crop_profiles_do_not_force_fixed_jlf_or_pesticide_sprays(self):
        for crop_key, profile in JADAM_KALIBRASI_TANAMAN.items():
            apps = profile["aplikasi"]
            self.assertEqual(apps["JLF"]["mode"], "berdasarkan_pengamatan")
            for code in ("JS", "JHS"):
                if code in apps:
                    self.assertEqual(apps[code]["mode"], "berdasarkan_pengamatan")
            if "JWA" in apps:
                self.assertEqual(apps["JWA"]["mode"], "pendamping_aplikasi")
            if "JMS" in apps:
                phases = apps["JMS"].get("fases", [apps["JMS"]])
                self.assertTrue(all(x["mode"] == "berdasarkan_pengamatan" for x in phases))

    def test_jms_planner_separates_soil_preparation_and_optional_root_treatment(self):
        self.calibration["cabai_rawit"]["aplikasi"]["JMS"] = JADAM_KALIBRASI_TANAMAN["cabai_rawit"]["aplikasi"]["JMS"]
        plan = buat_rencana_jadam(self.project, self.crop, self.profile, self.calibration)
        item = plan["input"][0]
        self.assertIsNone(item["tanggal_penggunaan_pertama"])
        self.assertIsNone(item["tanggal_mulai_produksi"])
        self.assertEqual(item["detail_fase"][0]["mode"], "berdasarkan_pengamatan")
        self.assertIn("soil foundation", item["detail_fase"][0]["fase"].lower())
        self.assertTrue(all(x["total_larutan_liter"] is None for x in item["detail_fase"]))


    def test_each_scheduled_phase_gets_its_own_production_and_quality_tasks(self):
        rencana = {"input": [{
            "kode": "JMS",
            "detail_fase": [
                {"fase": "Vegetatif", "mode": "terjadwal", "tanggal_mulai_produksi": "2026-12-10", "tanggal_penggunaan_pertama": "2026-12-12"},
                {"fase": "Generatif", "mode": "terjadwal", "tanggal_mulai_produksi": "2027-01-05", "tanggal_penggunaan_pertama": "2027-01-07"},
            ],
        }]}
        tasks = tugas_jadam_dari_rencana(rencana)
        self.assertEqual(len(tasks), 4)
        self.assertEqual(tasks[("Persiapan input JADAM", "Mulai persiapan input JADAM JMS untuk fase Vegetatif")], date(2026, 12, 10))
        self.assertEqual(tasks[("Persiapan input JADAM", "Mulai persiapan input JADAM JMS untuk fase Generatif")], date(2027, 1, 5))

    def test_conditional_and_companion_phases_create_review_tasks_not_production(self):
        rencana = {"input": [{
            "kode": "JS",
            "detail_fase": [
                {"fase": "Pemantauan penyakit", "mode": "berdasarkan_pengamatan", "tanggal_tinjau_kesiapan": "2027-01-10", "tanggal_penggunaan_pertama": "2027-01-12"},
            ],
        }, {
            "kode": "JWA",
            "detail_fase": [
                {"fase": "Aplikasi pendamping", "mode": "pendamping_aplikasi", "tanggal_penggunaan_pertama": "2027-01-12"},
            ],
        }]}
        tasks = tugas_jadam_dari_rencana(rencana)
        self.assertEqual(len(tasks), 2)
        self.assertFalse(any("Mulai persiapan" in desc for _, desc in tasks))
        self.assertEqual(tasks[("Pemantauan kebutuhan JADAM", "Tinjau kebutuhan input JADAM JS pada fase Pemantauan penyakit berdasarkan pengamatan; bukan perintah aplikasi")], date(2027, 1, 10))

    def test_stock_recommendation_uses_only_ready_stock(self):
        plan = {
            "input": [{
                "kode": "JMS",
                "nama": "JMS",
                "total_konsentrat_terjadwal_liter": 12,
                "batch_acuan_liter": 5,
                "bahan_resep": [{"bahan": "Pati", "jumlah": 1, "satuan": "kg"}],
                "detail_fase": [],
            }]
        }
        batches = [
            {"jenis": "JMS", "status": "siap_digunakan", "volume_tersedia_liter": 4},
            {"jenis": "JMS", "status": "menunggu_pemeriksaan", "volume_tersedia_liter": 100},
        ]
        result = hitung_rekomendasi_stok_jadam(plan, batches)[0]
        self.assertEqual(result["stok_layak_tersedia_liter"], 4)
        self.assertEqual(result["kekurangan_liter"], 8)
        self.assertEqual(result["jumlah_batch_tambahan"], 2)
        self.assertEqual(result["volume_produksi_disarankan_liter"], 10)
        self.assertEqual(result["bahan_produksi_disarankan"][0]["jumlah"], 2)

    def test_stock_recommendation_marks_unvalidated_need(self):
        plan = {"input": [{
            "kode": "JLF", "nama": "JLF",
            "total_konsentrat_terjadwal_liter": None,
            "batch_acuan_liter": None, "bahan_resep": [], "detail_fase": [],
        }]}
        result = hitung_rekomendasi_stok_jadam(plan, [])[0]
        self.assertEqual(result["status"], "belum_dapat_dihitung")
        self.assertIsNone(result["kekurangan_liter"])

    def test_project_plan_always_contains_all_five_jadam_inputs(self):
        plan = buat_rencana_jadam(self.project, self.crop, JADAM_MASTER, self.calibration)
        self.assertEqual({x["kode"] for x in plan["input"]}, {"JMS", "JLF", "JS", "JHS", "JWA"})
        for item in plan["input"]:
            self.assertTrue(item["detail_fase"])
        for code in ("JLF", "JS", "JHS", "JWA"):
            item = next(x for x in plan["input"] if x["kode"] == code)
            self.assertIsNone(item["total_konsentrat_terjadwal_liter"])

    def test_project_reserve_target_is_used_for_stock_gap_without_fabricating_recipe(self):
        plan = {"persiapan_input": {"target_stok": {"JS": 8}}, "input": [{
            "kode": "JS", "nama": "JS",
            "total_konsentrat_terjadwal_liter": None,
            "batch_acuan_liter": 10,
            "bahan_resep": [{"bahan": "Sulfur", "jumlah": 2.5, "satuan": "kg"}],
            "detail_fase": [],
        }]}
        result = hitung_rekomendasi_stok_jadam(plan, [])[0]
        self.assertEqual(result["kebutuhan_konsentrat_liter"], 8)
        self.assertEqual(result["target_stok_persiapan_liter"], 8)
        self.assertEqual(result["kekurangan_liter"], 8)
        self.assertEqual(result["jumlah_batch_tambahan"], 1)
        self.assertEqual(result["bahan_produksi_disarankan"][0]["jumlah"], 2.5)

    def test_conditional_input_has_no_automatic_total(self):
        self.calibration["cabai_rawit"]["aplikasi"]["JMS"]["mode"] = "berdasarkan_pengamatan"
        plan = buat_rencana_jadam(self.project, self.crop, self.profile, self.calibration)
        item = plan["input"][0]
        self.assertIsNone(item["jumlah_aplikasi_terjadwal"])
        self.assertIsNone(item["total_konsentrat_terjadwal_liter"])



class JadamBaseProgramCalculatorTests(unittest.TestCase):
    def test_scales_official_soil_program_to_200_square_meters(self):
        result = hitung_program_dasar_jadam(200)
        soil = next(x for x in result["program"] if x["kode"] == "soil_foundation")
        basic = next(x for x in result["program"] if x["kode"] == "basic_additional")
        jms_soil = next(x for x in soil["input"] if x["kode"] == "JMS")
        jlf_soil = next(x for x in soil["input"] if x["kode"] == "GC_JLF")
        jlf_basic = next(x for x in basic["input"] if x["kode"] == "GC_JLF")
        self.assertAlmostEqual(jms_soil["per_aplikasi"], 30.303, places=3)
        self.assertAlmostEqual(jms_soil["total_siklus"], 90.909, places=3)
        self.assertAlmostEqual(jlf_soil["per_aplikasi"], 3.636, places=3)
        self.assertAlmostEqual(jlf_basic["per_aplikasi"], 1.818, places=3)
        self.assertIsNone(jlf_basic["total_siklus"])

    def test_reference_program_displays_automatic_range_without_forcing_frequency(self):
        result = hitung_program_dasar_jadam(200)
        soil = next(x for x in result["program"] if x["kode"] == "soil_foundation")
        basic = next(x for x in result["program"] if x["kode"] == "basic_additional")
        jms = next(x for x in soil["input"] if x["kode"] == "JMS")
        gc_jlf = next(x for x in basic["input"] if x["kode"] == "GC_JLF")
        self.assertEqual(soil["jumlah_aplikasi_min"], 3)
        self.assertEqual(soil["jumlah_aplikasi_max"], 4)
        self.assertAlmostEqual(jms["total_siklus_min"], 90.909, places=3)
        self.assertAlmostEqual(jms["total_siklus_max"], 121.212, places=3)
        self.assertIsNone(basic["jumlah_aplikasi"])
        self.assertIsNone(gc_jlf["total_siklus"])
        self.assertAlmostEqual(gc_jlf["per_aplikasi"], 1.818, places=3)

    def test_user_frequency_updates_program_cycle_total(self):
        result = hitung_program_dasar_jadam(200, {"soil_foundation": 4, "basic_additional": 5})
        soil = next(x for x in result["program"] if x["kode"] == "soil_foundation")
        basic = next(x for x in result["program"] if x["kode"] == "basic_additional")
        jms_soil = next(x for x in soil["input"] if x["kode"] == "JMS")
        jlf_basic = next(x for x in basic["input"] if x["kode"] == "GC_JLF")
        self.assertEqual(soil["jumlah_aplikasi"], 4)
        self.assertEqual(basic["jumlah_aplikasi"], 5)
        self.assertAlmostEqual(jms_soil["total_siklus"], 121.212, places=3)
        self.assertAlmostEqual(jlf_basic["total_siklus"], 9.09, places=2)


    def test_reference_foliar_ranges_scale_to_200_square_meters(self):
        result = hitung_estimasi_referensi_jadam(200)
        self.assertAlmostEqual(result["volume_larutan_asumsi_liter"], 30.303, places=3)
        jms = next(x for x in result["input"] if x["kode"] == "JMS")
        js = next(x for x in result["input"] if x["kode"] == "JS")
        jhs = next(x for x in result["input"] if x["kode"] == "JHS")
        jwa = next(x for x in result["input"] if x["kode"] == "JWA")
        self.assertAlmostEqual(jms["per_aplikasi_min_liter"], 0.606, places=3)
        self.assertAlmostEqual(jms["per_aplikasi_max_liter"], 1.212, places=3)
        self.assertAlmostEqual(js["per_aplikasi_min_liter"], 0.03, places=2)
        self.assertAlmostEqual(js["per_aplikasi_max_liter"], 0.121, places=3)
        self.assertAlmostEqual(jhs["per_aplikasi_max_liter"], 1.212, places=3)
        self.assertAlmostEqual(jwa["per_aplikasi_max_liter"], 0.909, places=3)
        self.assertIsNone(js["total_siklus_min_liter"])
        self.assertAlmostEqual(result["jwa_khusus_jms_foliar_liter"], 0.182, places=3)

    def test_optional_foliar_frequency_calculates_scenario_not_mandatory_use(self):
        result = hitung_estimasi_referensi_jadam(200, {"JS": 2})
        js = next(x for x in result["input"] if x["kode"] == "JS")
        self.assertEqual(js["jumlah_aplikasi"], 2)
        self.assertAlmostEqual(js["total_siklus_min_liter"], 0.06, places=3)
        self.assertAlmostEqual(js["total_siklus_max_liter"], 0.242, places=3)
        self.assertEqual(js["status"], "berdasarkan_pengamatan")


class ProjectBudgetCalculationTests(unittest.TestCase):
    def test_budget_line_total_is_quantity_times_unit_price(self):
        self.assertEqual(hitung_total_anggaran(2.5, 12000), 30000)

    def test_zero_unit_price_is_allowed_for_self_produced_or_existing_material(self):
        self.assertEqual(hitung_total_anggaran(3, 0), 0)


if __name__ == "__main__":
    unittest.main()
