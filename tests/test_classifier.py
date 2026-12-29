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

    def test_dimensoes_cassete_extrai_mm_e_rejeita_rebaixo_maior_30cm(self):
        prod_ok = {
            "brand": "LG",
            "productName": "Ar Condicionado Split Cassete 1 Via Inverter LG 18.000 BTUs Quente e Frio 220V",
            "Dimensões Evaporadora 1 (LxAxP)mm": ["1180 x 132 x 450"],
        }
        res_ok = classificar_produto(prod_ok)
        self.assertIsNotNone(res_ok)
        dims = res_ok["dimensoes_evaporadora"]
        self.assertEqual(dims["rebaixo_forro_cm"], 13.2)
        self.assertEqual(dims["profundidade_horizontal_cm"], 45.0)
        self.assertEqual(dims["largura_cm"], 118.0)
        self.assertTrue(dims["atende_rebaixo_30cm"])

        prod_alto = {
            "brand": "Gree",
            "productName": "Ar Condicionado Split Cassete 1 Via Inverter Gree 18.000 BTUs Frio 220V",
            "Dimensões Evaporadora (AxLxP) cm": ["35,0 x 100,0 x 45,0"],
        }
        self.assertIsNone(classificar_produto(prod_alto))

    def test_calculo_prazo_entrega_ate_15_janeiro_pula_feriado_ano_novo(self):
        from datetime import date
        from scraper.stores import calcular_data_entrega

        base = date(2026, 12, 29)
        # 2 dias úteis: 30/12 e 31/12
        self.assertEqual(calcular_data_entrega("2bd", data_base=base), date(2026, 12, 31))
        # 3 dias úteis pula 01/01 (feriado) e fim de semana -> 04/01/2027
        self.assertEqual(calcular_data_entrega("3bd", data_base=base), date(2027, 1, 4))
        # 12 dias úteis chega exatamente em 15/01/2027
        self.assertEqual(calcular_data_entrega("12bd", data_base=base), date(2027, 1, 15))
        # 13 dias úteis passa do limite -> 18/01/2027
        self.assertEqual(calcular_data_entrega("13bd", data_base=base), date(2027, 1, 18))

    def test_carrier_aceito_no_cassete_e_rejeitado_no_split(self):
        cassete_carrier_18 = {
            "brand": "Springer Midea",
            "productName": "Ar Condicionado Split Cassete 1 Via Inverter Carrier 18000 BTU/h Frio 220V",
        }
        cassete_carrier_24 = {
            "brand": "Carrier",
            "productName": "Ar Condicionado Split Cassete 1 Via Carrier 24000 BTUs Quente e Frio Inverter 220V",
        }
        split_carrier_9 = {
            "brand": "Carrier",
            "productName": "Ar Condicionado Split Inverter Carrier 9000 BTUs Frio Wi-Fi 220V",
            "Classificação Energética": ["A"],
        }
        res_18 = classificar_produto(cassete_carrier_18)
        res_24 = classificar_produto(cassete_carrier_24)
        self.assertIsNotNone(res_18)
        self.assertEqual(res_18["marca"], "Carrier")
        self.assertEqual(res_18["categoria"], "cassete_18k")
        self.assertIsNotNone(res_24)
        self.assertEqual(res_24["marca"], "Carrier")
        self.assertEqual(res_24["categoria"], "cassete_24k")
        self.assertIsNone(classificar_produto(split_carrier_9))

    def test_recorde_historico_e_alerta_telegram(self):
        from scraper.notifier import montar_mensagem_telegram
        from scraper.run import calcular_recordes_historicos

        hist = [
            {
                "timestamp_brt": "29/12/2026 às 09:00 (Brasília)",
                "split_9k_min": 2100.0,
                "split_12k_min": 2400.0,
                "cassete_18k_min": 6000.0,
                "cassete_24k_min": 7600.0,
                "combo_18k": 15000.0,
                "combo_24k": 16600.0,
            },
            {
                "timestamp_brt": "29/12/2026 às 18:00 (Brasília)",
                "split_9k_min": 2050.0,
                "split_12k_min": 2300.0,
                "cassete_18k_min": 5900.0,
                "cassete_24k_min": 7600.0,
                "combo_18k": 14600.0,
                "combo_24k": 16300.0,
            },
        ]
        atuais = {
            "split_9k": 1990.0,     # novo recorde (-60 vs 2050)
            "split_12k": 2300.0,    # igual ao menor histórico
            "cassete_18k": 5980.0,  # acima do menor histórico (+80 vs 5900)
            "cassete_24k": 7500.0,  # novo recorde (-100 vs 7600)
            "combo_18k": 14560.0,   # novo recorde (-40 vs 14600)
            "combo_24k": 16350.0,   # acima (+50)
        }
        rec = calcular_recordes_historicos(hist, atuais, "30/12/2026 às 09:00 (Brasília)")
        self.assertTrue(rec["tem_novo_recorde"])
        self.assertEqual(rec["novos_recordes"], ["split_9k", "cassete_24k", "combo_18k"])
        self.assertEqual(rec["itens"]["split_9k"]["status"], "novo_recorde")
        self.assertEqual(rec["itens"]["split_9k"]["diferenca_vs_anterior"], -60.0)
        self.assertEqual(rec["itens"]["split_12k"]["status"], "igual_recorde")
        self.assertEqual(rec["itens"]["cassete_18k"]["status"], "acima_recorde")
        self.assertEqual(rec["itens"]["cassete_18k"]["diferenca_vs_anterior"], 80.0)

        # Verificar que a mensagem Telegram exibe o banner de novo recorde
        fake_payload = {
            "cep_formatado": "74911-110",
            "atualizado_brt": "30/12/2026 às 09:00 (Brasília)",
            "categorias": {"split_9k": [], "split_12k": [], "cassete_18k": [], "cassete_24k": []},
            "comparativo_cassete": {},
            "combo_total": {"com_cassete_18k_pix": 14560.0, "com_cassete_24k_pix": 16350.0},
            "recordes_historicos": rec,
        }
        msg = montar_mensagem_telegram(fake_payload)
        self.assertIn("NOVO MENOR PREÇO HISTÓRICO ENCONTRADO", msg)
        self.assertIn("Split 9.000 BTUs", msg)
        self.assertIn("NOVO RECORDE!", msg)


if __name__ == "__main__":
    unittest.main()
