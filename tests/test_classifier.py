"""Testes unitários para classificação de aparelhos e extração de preços PIX/parcelado."""

import unittest

from scraper.classifier import classificar_produto, extrair_precos_vtex


class TestClassifier(unittest.TestCase):
    def test_aceita_split_9k_inverter_classe_a_wifi_220v_frio(self):
        prod = {
            "brand": "LG",
            "productName": "Ar Condicionado Split Dual Inverter AI Voice 9.000 BTUs Frio 220V Wi-Fi",
            "Classificação Energética": ["A"],
            "Ciclo": ["Frio"],
            "description": "Tecnologia Dual Inverter com Wi-Fi LG ThinQ",
        }
        res = classificar_produto(prod)
        self.assertIsNotNone(res)
        self.assertEqual(res["categoria"], "split_9k")
        self.assertEqual(res["marca"], "LG")
        self.assertTrue(res["wifi"])

    def test_rejeita_split_127v(self):
        prod = {
            "brand": "Samsung",
            "productName": "Ar Condicionado Split Inverter WindFree AI 9.000 BTUs Frio 127V Wi-Fi",
            "Classificação Energética": ["A"],
        }
        self.assertIsNone(classificar_produto(prod))

    def test_rejeita_split_quente_frio(self):
        prod = {
            "brand": "Midea",
            "productName": "Ar Condicionado Split Inverter Midea AI Ecomaster 12.000 BTUs Quente e Frio 220V Wi-Fi",
            "Classificação Energética": ["A"],
        }
        self.assertIsNone(classificar_produto(prod))

    def test_rejeita_split_sem_wifi(self):
        prod = {
            "brand": "Samsung",
            "productName": "Ar Condicionado Split Digital Inverter Ultra 9.000 BTUs Frio 220V",
            "Classificação Energética": ["A"],
            "Wi-Fi": ["Não"],
        }
        self.assertIsNone(classificar_produto(prod))

    def test_rejeita_multisplit_e_combos(self):
        multi = {
            "brand": "LG",
            "productName": "Ar Condicionado Multi Split Inverter LG 18.000 (9.000 + 9.000) Frio 220V Wi-Fi",
        }
        lavadora = {
            "brand": "Samsung",
            "productName": "Lavadora 11kg 220V + Ar-condicionado WindFree 12.000 BTUs Frio",
        }
        evap = {
            "brand": "LG",
            "productName": "Evaporadora Cassete 1 Via Inverter LG 18.000 BTUs 220V",
        }
        self.assertIsNone(classificar_produto(multi))
        self.assertIsNone(classificar_produto(lavadora))
        self.assertIsNone(classificar_produto(evap))

    def test_aceita_cassete_1_via_18k_e_24k_e_gree_22k(self):
        lg_18 = {
            "brand": "LG",
            "productName": "Ar Condicionado Split Cassete 1 Via Inverter LG 18.000 BTUs Quente e Frio 220V",
        }
        lg_24 = {
            "brand": "LG",
            "productName": "Ar Condicionado Split Cassete 1 Via Inverter LG 24.000 BTUs Quente e Frio 220V",
        }
        gree_22 = {
            "brand": "Gree",
            "productName": "Ar Condicionado Cassete 1 Via G-Línea Inverter 22.000 BTUs Frio 220V",
        }
        self.assertEqual(classificar_produto(lg_18)["categoria"], "cassete_18k")
        self.assertEqual(classificar_produto(lg_24)["categoria"], "cassete_24k")
        res_gree = classificar_produto(gree_22)
        self.assertEqual(res_gree["categoria"], "cassete_24k")
        self.assertEqual(res_gree["btus"], 22000)

    def test_extrai_pix_e_parcelado_sem_juros(self):
        co = {
            "Price": 2500.0,
            "ListPrice": 2800.0,
            "Installments": [
                {"PaymentSystemName": "Pix", "NumberOfInstallments": 1, "InterestRate": 0, "Value": 2250.0, "TotalValuePlusInterestRate": 2250.0},
                {"PaymentSystemName": "Visa", "NumberOfInstallments": 10, "InterestRate": 0, "Value": 250.0, "TotalValuePlusInterestRate": 2500.0},
            ],
        }
        p = extrair_precos_vtex(co)
        self.assertEqual(p["preco_pix"], 2250.0)
        self.assertEqual(p["preco_parcelado"], 2500.0)
        self.assertEqual(p["max_parcelas_sem_juros"], 10)
        self.assertEqual(p["desconto_pix_pct"], 10.0)

    def test_extrai_pix_de_promotion_teaser(self):
        co = {
            "Price": 2000.0,
            "ListPrice": 2000.0,
            "Installments": [
                {"PaymentSystemName": "Mastercard", "NumberOfInstallments": 10, "InterestRate": 0, "Value": 200.0, "TotalValuePlusInterestRate": 2000.0},
            ],
            "PromotionTeasers": [
                {"Name": "Desconto de 5% em compras parceladas em 1x", "Effects": {"Parameters": [{"Name": "PercentualDiscount", "Value": "5.0"}]}}
            ],
        }
        p = extrair_precos_vtex(co)
        self.assertEqual(p["preco_pix"], 1900.0)
        self.assertEqual(p["desconto_pix_pct"], 5.0)


if __name__ == "__main__":
    unittest.main()
