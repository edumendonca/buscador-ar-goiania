(function () {
  "use strict";

  const state = {
    data: null,
    history: [],
    activeCategory: "split_9k",
    storeType: "all",
    brand: "all",
    sortBy: "pix_frete",
    query: "",
    // Escolhas personalizadas pelo usuário para o simulador do pacote
    customPicks: {
      split_9k: null,
      split_12k: null,
      cassete_18k: null,
      cassete_24k: null,
    },
  };

  function brl(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toLocaleString("pt-BR", {
      style: "currency",
      currency: "BRL",
    });
  }

  function esc(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function offerKey(of) {
    return `${of.loja_id}::${of.sku_id}`;
  }

  function getSelectedOffer(cat) {
    const lista = state.data?.categorias?.[cat] || [];
    if (!lista.length) return null;
    const custom = state.customPicks[cat];
    if (custom) {
      const found = lista.find((o) => offerKey(o) === custom);
      if (found) return found;
    }
    return lista[0];
  }

  function hasCustomPicks() {
    return Object.values(state.customPicks).some(Boolean);
  }

  function renderHeader() {
    const d = state.data;
    document.getElementById("meta-cep").textContent = `CEP ${d.cep_formatado}`;
    if (d.data_limite_entrega_br) {
      document.getElementById("meta-deadline").textContent = `Entrega até ${d.data_limite_entrega_br}`;
    }
    if (d.max_profundidade_cassete_cm) {
      document.getElementById("meta-depth").textContent = `Rebaixo Cassete ≤ ${d.max_profundidade_cassete_cm} cm`;
    }
    document.getElementById("meta-updated").textContent = d.atualizado_brt;
    document.getElementById("meta-count").textContent = `${d.total_ofertas} ofertas`;

    ["split_9k", "split_12k", "cassete_18k", "cassete_24k"].forEach((cat) => {
      const el = document.getElementById(`count-${cat}`);
      if (el) el.textContent = (d.categorias[cat] || []).length;
    });
  }

  function renderCombo() {
    const o9 = getSelectedOffer("split_9k");
    const o12 = getSelectedOffer("split_12k");
    const o18 = getSelectedOffer("cassete_18k");
    const o24 = getSelectedOffer("cassete_24k");

    const resetBtn = document.getElementById("btn-reset-combo");
    resetBtn.hidden = !hasCustomPicks();

    const custo2x9Pix = o9 ? o9.total_2x_pix_com_frete : null;
    const custo2x12Pix = o12 ? o12.total_2x_pix_com_frete : null;
    const custo2x9Parc = o9
      ? o9.preco_parcelado * 2 + (o9.frete_2x ?? o9.frete_1x * 2)
      : null;
    const custo2x12Parc = o12
      ? o12.preco_parcelado * 2 + (o12.frete_2x ?? o12.frete_1x * 2)
      : null;

    const total18Pix =
      custo2x9Pix !== null && custo2x12Pix !== null && o18
        ? custo2x9Pix + custo2x12Pix + o18.total_pix_com_frete
        : null;
    const total24Pix =
      custo2x9Pix !== null && custo2x12Pix !== null && o24
        ? custo2x9Pix + custo2x12Pix + o24.total_pix_com_frete
        : null;

    const total18Parc =
      custo2x9Parc !== null && custo2x12Parc !== null && o18
        ? custo2x9Parc + custo2x12Parc + o18.total_parcelado_com_frete
        : null;
    const total24Parc =
      custo2x9Parc !== null && custo2x12Parc !== null && o24
        ? custo2x9Parc + custo2x12Parc + o24.total_parcelado_com_frete
        : null;

    const diffCombo =
      total18Pix !== null && total24Pix !== null ? total24Pix - total18Pix : null;

    function buildCard(titulo, badgeText, badgeSecondary, totalPix, totalParc, casseteOffer, casseteLabel) {
      const f9Txt = o9
        ? (o9.frete_2x === 0 ? "frete grátis" : `frete 2 un. ${brl(o9.frete_2x ?? o9.frete_1x * 2)}`)
        : "";
      const f12Txt = o12
        ? (o12.frete_2x === 0 ? "frete grátis" : `frete 2 un. ${brl(o12.frete_2x ?? o12.frete_1x * 2)}`)
        : "";
      const fcTxt = casseteOffer
        ? (casseteOffer.frete_1x === 0 ? "frete grátis" : `frete ${brl(casseteOffer.frete_1x)}`)
        : "";

      return `
        <article class="combo-card">
          <div class="combo-card-top">
            <h3 class="combo-title">${esc(titulo)}</h3>
            <span class="combo-badge ${badgeSecondary ? "secondary" : ""}">${esc(badgeText)}</span>
          </div>
          <div class="combo-price-row">
            <div class="combo-total-pix mono">${brl(totalPix)}</div>
            <div class="combo-total-sub">
              PIX c/ frete · Parcelado: <strong class="mono">${brl(totalParc)}</strong>
            </div>
          </div>
          <ul class="combo-breakdown">
            <li>
              <span class="combo-item-name">
                <strong>2× 9.000 BTUs:</strong>
                ${o9 ? `<a href="${esc(o9.link)}" target="_blank" rel="noopener">${esc(o9.marca)} · ${esc(o9.loja_nome)}</a> (${f9Txt})` : "Indisponível"}
              </span>
              <span class="combo-item-price mono">${brl(custo2x9Pix)}</span>
            </li>
            <li>
              <span class="combo-item-name">
                <strong>2× 12.000 BTUs:</strong>
                ${o12 ? `<a href="${esc(o12.link)}" target="_blank" rel="noopener">${esc(o12.marca)} · ${esc(o12.loja_nome)}</a> (${f12Txt})` : "Indisponível"}
              </span>
              <span class="combo-item-price mono">${brl(custo2x12Pix)}</span>
            </li>
            <li>
              <span class="combo-item-name">
                <strong>1× ${esc(casseteLabel)}:</strong>
                ${casseteOffer ? `<a href="${esc(casseteOffer.link)}" target="_blank" rel="noopener">${esc(casseteOffer.marca)} ${casseteOffer.btus.toLocaleString("pt-BR")} · ${esc(casseteOffer.loja_nome)}</a> (${fcTxt})` : "Indisponível"}
              </span>
              <span class="combo-item-price mono">${brl(casseteOffer?.total_pix_com_frete)}</span>
            </li>
          </ul>
        </article>
      `;
    }

    const diffLabel =
      diffCombo !== null
        ? `${diffCombo >= 0 ? "+" : "-"}${brl(Math.abs(diffCombo))} vs 18k`
        : "Opção 24k";

    document.getElementById("combo-grid").innerHTML =
      buildCard(
        "Cenário A · Com Cassete 1 Via 18.000 BTUs",
        hasCustomPicks() ? "Pacote personalizado" : "Menor custo total",
        false,
        total18Pix,
        total18Parc,
        o18,
        "Cassete 18k"
      ) +
      buildCard(
        "Cenário B · Com Cassete 1 Via 24.000 BTUs (ou Gree 22k)",
        diffLabel,
        true,
        total24Pix,
        total24Parc,
        o24,
        "Cassete 24k/22k"
      );
  }

  function renderCasseteCompare() {
    const comp = state.data.comparativo_cassete;
    const tbody = document.getElementById("cassete-compare-body");

    function cellOffer(of) {
      if (!of) return `<span class="cell-detail">Sem estoque com entrega até 15/01 no CEP 74911-110</span>`;
      const freteTxt = of.frete_1x === 0 ? "Frete GRÁTIS" : `Frete ${brl(of.frete_1x)}`;
      const gynTag = of.loja_tipo === "fisica_goiania" ? " · Loja Física GYN" : "";
      const dataTag = of.data_entrega_br ? ` · Entrega até ${of.data_entrega_br}` : "";
      const dims = of.dimensoes_evaporadora;
      const dimsLine = dims
        ? `<div class="cell-detail">Evap.: rebaixo <strong>${dims.rebaixo_forro_cm.toFixed(1).replace(".", ",")} cm</strong> (≤ 30 cm) · prof. horiz. ${dims.profundidade_horizontal_cm.toFixed(1).replace(".", ",")} cm · larg. ${dims.largura_cm.toFixed(1).replace(".", ",")} cm</div>`
        : "";
      return `
        <div class="cell-price mono">${brl(of.total_pix_com_frete)}</div>
        <div class="cell-detail">
          ${esc(of.marca)} ${of.btus.toLocaleString("pt-BR")} BTUs · ${esc(of.ciclo)} · ${esc(of.loja_nome)}${gynTag}
        </div>
        <div class="cell-detail">
          PIX ${brl(of.preco_pix)} + ${freteTxt}${dataTag} · ${of.max_parcelas_sem_juros}× ${brl(of.valor_parcela_sem_juros)} s/ juros
        </div>
        ${dimsLine}
        <a class="cell-link" href="${esc(of.link)}" target="_blank" rel="noopener">Comprar na loja ↗</a>
      `;
    }

    function cellDiff(diff, pct) {
      if (diff === null || diff === undefined) return `<span class="cell-detail">—</span>`;
      const sinal = diff >= 0 ? "+" : "-";
      const pctTxt = pct !== undefined && pct !== null ? ` (${pct >= 0 ? "+" : ""}${pct.toFixed(1)}%)` : "";
      return `<span class="diff-pill mono">${sinal}${brl(Math.abs(diff))}${pctTxt}</span>`;
    }

    const rows = [];
    rows.push(`
      <tr class="row-highlight">
        <td>
          <strong>Menor preço geral</strong>
          <div class="cell-detail">Entre todas as 4 marcas</div>
        </td>
        <td>${cellOffer(comp.melhor_18k)}</td>
        <td>${cellOffer(comp.melhor_24k)}</td>
        <td>${cellDiff(comp.diferenca_pix_com_frete, comp.diferenca_percentual)}</td>
      </tr>
    `);

    (comp.por_marca || []).forEach((item) => {
      const pct =
        item.melhor_18k && item.diferenca_pix_com_frete !== null
          ? (item.diferenca_pix_com_frete / item.melhor_18k.total_pix_com_frete) * 100
          : null;
      rows.push(`
        <tr>
          <td>
            <strong>${esc(item.marca)}</strong>
            ${item.observacao ? `<div class="cell-detail">${esc(item.observacao)}</div>` : ""}
          </td>
          <td>${cellOffer(item.melhor_18k)}</td>
          <td>${cellOffer(item.melhor_24k)}</td>
          <td>${cellDiff(item.diferenca_pix_com_frete, pct)}</td>
        </tr>
      `);
    });

    tbody.innerHTML = rows.join("");
  }

  function renderOffers() {
    const cat = state.activeCategory;
    const raw = [...(state.data.categorias[cat] || [])];
    const isSplit = cat === "split_9k" || cat === "split_12k";

    // Destaque loja física Goiânia
    const gynBox = document.getElementById("gyn-highlight");
    const melhorGyn = state.data.melhores_fisicas_goiania?.[cat];
    if (melhorGyn && state.storeType !== "online") {
      const retTxt = melhorGyn.retirada_goiania
        ? ` · Retirada grátis em ${melhorGyn.retirada_goiania.prazo}`
        : "";
      const dataTxt = melhorGyn.data_entrega_br
        ? ` · Entrega até ${melhorGyn.data_entrega_br}`
        : "";
      const freteTxt =
        melhorGyn.frete_1x === 0
          ? "Frete GRÁTIS para 74911-110"
          : `Frete ${brl(melhorGyn.frete_1x)}`;
      gynBox.hidden = false;
      gynBox.innerHTML = `
        <div>
          <strong>Menor preço em loja física de Goiânia:</strong>
          <span class="mono"><strong>${brl(melhorGyn.total_pix_com_frete)}</strong></span>
          (${esc(melhorGyn.loja_nome)} · ${esc(melhorGyn.marca)} · ${freteTxt}${dataTxt}${retTxt})
        </div>
        <a class="btn-primary" href="${esc(melhorGyn.link)}" target="_blank" rel="noopener">
          Ver na ${esc(melhorGyn.loja_nome)} ↗
        </a>
      `;
    } else {
      gynBox.hidden = true;
    }

    // Filtrar
    const q = state.query.trim().toLowerCase();
    const filtered = raw.filter((of) => {
      if (state.storeType !== "all" && of.loja_tipo !== state.storeType) return false;
      if (state.brand !== "all" && of.marca !== state.brand) return false;
      if (q) {
        const hay = `${of.titulo} ${of.marca} ${of.loja_nome} ${of.loja_cidade} ${of.modelo_ref}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    // Ordenar (mantendo ofertas com frete confirmado antes de ofertas sem cotação automática de frete)
    filtered.sort((a, b) => {
      const confDiff = Number(Boolean(a.frete_a_confirmar)) - Number(Boolean(b.frete_a_confirmar));
      if (confDiff !== 0) return confDiff;
      if (state.sortBy === "parcelado_frete") {
        return a.total_parcelado_com_frete - b.total_parcelado_com_frete;
      }
      if (state.sortBy === "total_2x" && isSplit) {
        return a.total_2x_pix_com_frete - b.total_2x_pix_com_frete;
      }
      if (state.sortBy === "frete") {
        return a.frete_1x - b.frete_1x || a.total_pix_com_frete - b.total_pix_com_frete;
      }
      return a.total_pix_com_frete - b.total_pix_com_frete;
    });

    const container = document.getElementById("offers-list");
    if (!filtered.length) {
      container.innerHTML = `
        <div class="empty-state">
          Nenhuma oferta encontrada com esses filtros (prazo máximo até 15/01/2027). Tente limpar a busca ou selecionar "Todas as lojas" / "Todas marcas".
        </div>
      `;
      return;
    }

    const picked = getSelectedOffer(cat);
    const pickedKey = picked ? offerKey(picked) : "";

    container.innerHTML = filtered
      .map((of, idx) => {
        const isWinner = idx === 0 && !of.frete_a_confirmar;
        const isPicked = offerKey(of) === pickedKey;
        const prazoSuffix = of.data_entrega_br
          ? ` (até ${of.data_entrega_br}${of.prazo_entrega ? ` · ${of.prazo_entrega}` : ""})`
          : of.prazo_entrega
            ? ` (${of.prazo_entrega})`
            : "";
        const freteTxt = of.frete_a_confirmar
          ? "Frete/prazo a confirmar no site"
          : of.frete_1x === 0
            ? `Frete GRÁTIS${prazoSuffix}`
            : `Frete ${brl(of.frete_1x)}${prazoSuffix}`;

        const retBadge =
          of.retirada_goiania && of.retirada_goiania.disponivel
            ? `<span class="badge free">Retira em Goiânia ${of.retirada_goiania.preco === 0 ? "GRÁTIS" : brl(of.retirada_goiania.preco)} (${esc(of.retirada_goiania.prazo)})</span>`
            : "";

        const dataBadge = of.data_entrega_br
          ? `<span class="badge accent">Chega até ${esc(of.data_entrega_br.slice(0, 5))}</span>`
          : of.frete_a_confirmar
            ? `<span class="badge">Conferir frete/prazo no site</span>`
            : "";

        const dims = of.dimensoes_evaporadora;
        const dimsBadge = dims
          ? `<span class="badge">Rebaixo ${dims.rebaixo_forro_cm.toFixed(1).replace(".", ",")} cm (≤ 30 cm)</span><span class="badge">Prof. horiz. ${dims.profundidade_horizontal_cm.toFixed(1).replace(".", ",")} cm</span>`
          : "";

        const btuLabel =
          cat === "cassete_24k" && of.btus === 22000
            ? `<span class="badge accent">22.000 BTUs</span>`
            : `<span class="badge">${of.btus.toLocaleString("pt-BR")} BTUs</span>`;

        const classeLabel =
          of.classe_energetica && of.classe_energetica !== "Não informada"
            ? `<span class="badge">Procel ${esc(of.classe_energetica.replace("*", ""))}</span>`
            : "";

        const wifiLabel = of.wifi
          ? `<span class="badge">Wi-Fi</span>`
          : `<span class="badge">Wi-Fi: ${esc(of.wifi_detalhe)}</span>`;

        const catRecorde = state.data.recordes_historicos?.itens?.[cat];
        let recordBadge = "";
        if (isWinner && catRecorde) {
          if (catRecorde.status === "novo_recorde") {
            const econ = Math.abs(catRecorde.diferenca_vs_anterior || 0);
            recordBadge = `<span class="badge record">Novo menor preço histórico (-${brl(econ)})</span>`;
          } else if (catRecorde.status === "igual_recorde") {
            recordBadge = `<span class="badge free">Menor preço já registrado</span>`;
          } else if (catRecorde.status === "acima_recorde") {
            recordBadge = `<span class="badge">+${brl(catRecorde.diferenca_vs_anterior)} acima do menor histórico (${brl(catRecorde.menor_historico)})</span>`;
          }
        }

        const line2x = isSplit
          ? of.frete_a_confirmar
            ? `<div class="price-2x mono">2 un. (sem frete): ${brl(of.total_2x_pix_com_frete)}</div>`
            : `<div class="price-2x mono">2 un. c/ frete: ${brl(of.total_2x_pix_com_frete)} (${of.frete_2x === 0 ? "frete grátis" : `frete ${brl(of.frete_2x ?? of.frete_1x * 2)}`})</div>`
          : "";

        return `
          <article class="offer-card ${isWinner ? "is-winner" : ""}">
            <div class="rank-num">#${idx + 1}</div>
            <img
              class="offer-thumb"
              src="${esc(of.imagem)}"
              alt="${esc(of.titulo)}"
              referrerpolicy="no-referrer"
              loading="lazy"
            />
            <div class="offer-info">
              <div class="offer-badges">
                <span class="badge brand">${esc(of.marca)}</span>
                ${recordBadge}
                ${btuLabel}
                ${classeLabel}
                ${wifiLabel}
                <span class="badge">${esc(of.voltagem)} · ${esc(of.ciclo)}</span>
                ${
                  of.loja_tipo === "fisica_goiania"
                    ? `<span class="badge gyn">Loja Física Goiânia</span>`
                    : `<span class="badge">Online</span>`
                }
                ${!of.frete_a_confirmar && of.frete_1x === 0 ? `<span class="badge free">Frete Grátis</span>` : ""}
                ${dataBadge}
                ${dimsBadge}
                ${retBadge}
              </div>
              <div class="offer-title">${esc(of.titulo)}</div>
              <div class="offer-store-line">
                <strong>${esc(of.loja_nome)}</strong>
                <span>·</span>
                <span>${esc(of.loja_cidade)}</span>
                ${of.desconto_pix_pct > 0 ? `<span>· ${of.desconto_pix_pct}% OFF no PIX</span>` : ""}
              </div>
            </div>
            <div class="offer-pricing">
              <div class="price-final mono">${brl(of.total_pix_com_frete)}</div>
              <div class="price-breakdown">
                PIX <strong class="mono">${brl(of.preco_pix)}</strong> + ${esc(freteTxt)}
              </div>
              <div class="price-installment">
                ${of.max_parcelas_sem_juros}× de <span class="mono">${brl(of.valor_parcela_sem_juros)}</span> s/ juros
                (total c/ frete <span class="mono">${brl(of.total_parcelado_com_frete)}</span>)
              </div>
              ${line2x}
            </div>
            <div class="offer-actions">
              <a class="btn-primary" href="${esc(of.link)}" target="_blank" rel="noopener">
                Comprar ↗
              </a>
              <button
                type="button"
                class="btn-secondary ${isPicked ? "selected" : ""}"
                data-pick-cat="${cat}"
                data-pick-key="${esc(offerKey(of))}"
              >
                ${isPicked ? "✓ No pacote" : "Usar no pacote"}
              </button>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function renderHistory() {
    const container = document.getElementById("history-container");
    const hist = state.history || [];
    if (!hist.length) {
      container.innerHTML = `<p class="section-desc">O histórico aparecerá após as primeiras coletas automáticas.</p>`;
      return;
    }

    if (hist.length === 1) {
      const p = hist[0];
      container.innerHTML = `
        <p class="section-desc" style="margin-bottom: 12px;">
          Primeira coleta registrada em <strong>${esc(p.timestamp_brt)}</strong>. A partir da próxima execução automática (2× ao dia), o gráfico de tendência de queda/alta será desenhado aqui.
        </p>
        <div class="table-scroll">
          <table class="compare-table">
            <thead>
              <tr>
                <th>Data (Brasília)</th>
                <th>Menor Split 9k</th>
                <th>Menor Split 12k</th>
                <th>Menor Cassete 18k</th>
                <th>Menor Cassete 24k/22k</th>
                <th>Pacote c/ 18k</th>
                <th>Pacote c/ 24k</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>${esc(p.timestamp_brt)}</td>
                <td class="mono">${brl(p.split_9k_min)}</td>
                <td class="mono">${brl(p.split_12k_min)}</td>
                <td class="mono">${brl(p.cassete_18k_min)}</td>
                <td class="mono">${brl(p.cassete_24k_min)}</td>
                <td class="mono"><strong>${brl(p.combo_18k)}</strong></td>
                <td class="mono"><strong>${brl(p.combo_24k)}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
      `;
      return;
    }

    // Gráfico SVG limpo para >= 2 pontos (Pacote c/ 18k e Pacote c/ 24k)
    const width = 960;
    const height = 220;
    const padL = 78;
    const padR = 24;
    const padT = 18;
    const padB = 34;

    const vals = [];
    hist.forEach((p) => {
      if (p.combo_18k) vals.push(p.combo_18k);
      if (p.combo_24k) vals.push(p.combo_24k);
    });
    const minV = Math.min(...vals) * 0.98;
    const maxV = Math.max(...vals) * 1.02;
    const spanV = Math.max(maxV - minV, 100);

    const xOf = (i) => padL + (i / (hist.length - 1)) * (width - padL - padR);
    const yOf = (v) => padT + (1 - (v - minV) / spanV) * (height - padT - padB);

    function polyline(key) {
      return hist
        .map((p, i) => (p[key] != null ? `${xOf(i).toFixed(1)},${yOf(p[key]).toFixed(1)}` : null))
        .filter(Boolean)
        .join(" ");
    }

    const ticks = [0, 0.5, 1].map((t) => {
      const v = minV + t * spanV;
      const y = yOf(v);
      return `
        <line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="#e4e1d8" stroke-dasharray="3,3" />
        <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#6f7782" font-family="JetBrains Mono, monospace">${brl(v)}</text>
      `;
    });

    const firstLabel = hist[0].timestamp_brt.split(" ")[0];
    const lastLabel = hist[hist.length - 1].timestamp_brt.split(" ")[0];

    container.innerHTML = `
      <div class="history-legend">
        <span><span class="legend-dot" style="background:#0d6968"></span>Pacote completo c/ Cassete 18k</span>
        <span><span class="legend-dot" style="background:#9a4a0c"></span>Pacote completo c/ Cassete 24k/22k</span>
        <span class="mono" style="margin-left:auto">${hist.length} coletas registradas</span>
      </div>
      <svg class="history-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Evolução dos preços do pacote completo">
        ${ticks.join("")}
        <polyline fill="none" stroke="#0d6968" stroke-width="2.5" points="${polyline("combo_18k")}" />
        <polyline fill="none" stroke="#9a4a0c" stroke-width="2.5" points="${polyline("combo_24k")}" />
        <text x="${padL}" y="${height - 8}" font-size="11" fill="#6f7782">${esc(firstLabel)}</text>
        <text x="${width - padR}" y="${height - 8}" text-anchor="end" font-size="11" fill="#6f7782">${esc(lastLabel)}</text>
      </svg>
    `;
  }

  function renderStores() {
    const mon = document.getElementById("monitored-stores-list");
    mon.innerHTML = (state.data.lojas_monitoradas || [])
      .map(
        (l) => `
        <li class="store-status-item">
          <div>
            <strong><a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.loja_nome)}</a></strong>
            ${l.loja_tipo === "fisica_goiania" ? `<span class="badge gyn" style="margin-left:6px">Física Goiânia</span>` : ""}
            <div class="cell-detail">${esc(l.observacao)}</div>
          </div>
          <div class="mono" style="white-space:nowrap;text-align:right">
            <strong>${l.ofertas_com_frete_cep}</strong> ofertas
            <div class="cell-detail">${l.produtos_varridos} varridos</div>
          </div>
        </li>
      `
      )
      .join("");

    const ref = document.getElementById("reference-stores-list");
    ref.innerHTML = (state.data.lojas_referencia_goiania || [])
      .map(
        (r) => `
        <li class="ref-store-item">
          <div>
            <strong>${esc(r.nome)}</strong>
            <div class="cell-detail">${esc(r.endereco)} · ${esc(r.observacao)}</div>
            <div class="ref-links">
              <a href="${esc(r.url_9k)}" target="_blank" rel="noopener">Splits 9k ↗</a>
              <a href="${esc(r.url_12k)}" target="_blank" rel="noopener">Splits 12k ↗</a>
              <a href="${esc(r.url_cassete)}" target="_blank" rel="noopener">Cassete 1 Via ↗</a>
            </div>
          </div>
        </li>
      `
      )
      .join("");
  }

  function bindEvents() {
    document.getElementById("category-tabs").addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-cat]");
      if (!btn) return;
      state.activeCategory = btn.dataset.cat;
      document.querySelectorAll(".tab-btn").forEach((b) => {
        const active = b.dataset.cat === state.activeCategory;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      renderOffers();
    });

    document.querySelectorAll("[data-store-type]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.storeType = btn.dataset.storeType;
        document.querySelectorAll("[data-store-type]").forEach((b) => {
          b.classList.toggle("active", b.dataset.storeType === state.storeType);
        });
        renderOffers();
      });
    });

    document.getElementById("brand-filters").addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-brand]");
      if (!btn) return;
      state.brand = btn.dataset.brand;
      document.querySelectorAll("[data-brand]").forEach((b) => {
        b.classList.toggle("active", b.dataset.brand === state.brand);
      });
      renderOffers();
    });

    document.getElementById("sort-select").addEventListener("change", (ev) => {
      state.sortBy = ev.target.value;
      renderOffers();
    });

    document.getElementById("search-input").addEventListener("input", (ev) => {
      state.query = ev.target.value;
      renderOffers();
    });

    document.getElementById("offers-list").addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-pick-key]");
      if (!btn) return;
      const cat = btn.dataset.pickCat;
      const key = btn.dataset.pickKey;
      state.customPicks[cat] = state.customPicks[cat] === key ? null : key;
      renderCombo();
      renderOffers();
    });

    document.getElementById("btn-reset-combo").addEventListener("click", () => {
      state.customPicks = {
        split_9k: null,
        split_12k: null,
        cassete_18k: null,
        cassete_24k: null,
      };
      renderCombo();
      renderOffers();
    });
  }

  function renderRecordBanner() {
    const banner = document.getElementById("record-banner");
    const rec = state.data?.recordes_historicos;
    if (!banner || !rec || !rec.tem_novo_recorde || !(rec.novos_recordes || []).length) {
      if (banner) banner.hidden = true;
      return;
    }
    const labels = {
      split_9k: "Split 9.000 BTUs",
      split_12k: "Split 12.000 BTUs",
      cassete_18k: "Cassete 1 Via 18.000 BTUs",
      cassete_24k: "Cassete 1 Via 24.000 / 22.000 BTUs",
      combo_18k: "Pacote completo c/ Cassete 18k",
      combo_24k: "Pacote completo c/ Cassete 24k/22k",
    };
    const itemsHtml = rec.novos_recordes
      .map((k) => {
        const info = rec.itens?.[k];
        if (!info) return "";
        const econ = Math.abs(info.diferenca_vs_anterior || 0);
        const pct = Math.abs(info.diferenca_pct || 0).toFixed(1).replace(".", ",");
        return `<li><strong>${esc(labels[k] || k)}:</strong> <span class="mono"><strong>${brl(info.preco_atual)}</strong></span> (menor histórico anterior: <span class="mono">${brl(info.menor_anterior)}</span> · economia de <span class="mono"><strong>${brl(econ)} / -${pct}%</strong></span>)</li>`;
      })
      .join("");

    banner.hidden = false;
    banner.innerHTML = `
      <h2 class="record-banner-title">Novo menor preço histórico encontrado nesta atualização!</h2>
      <ul class="record-banner-list">${itemsHtml}</ul>
    `;
  }

  function renderGynVisitGuide() {
    const cardsEl = document.getElementById("gyn-visit-cards");
    const tbody = document.getElementById("gyn-visit-body");
    const guia = state.data?.guia_visita_goiania;
    if (!cardsEl || !tbody || !guia) return;

    const rot = guia.roteiro_anhanguera;
    const v18 = guia.vencedora_18k;
    const comb = guia.combinacao_local_otima;

    const cardsHtml = [];

    if (rot) {
      cardsHtml.push(`
        <article class="visit-card is-highlight">
          <div class="visit-card-tag">🏆 Melhor Roteiro (3 lojas em 1 manhã)</div>
          <h3 class="visit-card-title">${esc(rot.loja_ancora)} + vizinhas</h3>
          <p class="visit-card-addr">${esc(rot.endereco)} · <strong>${esc(rot.telefone)}</strong></p>
          <p class="visit-card-desc">
            Estoque físico real com <strong>retirada em 30 min</strong> e 10x s/ juros.
            ${rot.combo_24k_retirando ? `Menor combo de loja única c/ Cassete 22k/24k (<span class="mono"><strong>${brl(rot.combo_24k_retirando)}</strong></span> retirando).` : ""}
          </p>
          <ul class="visit-sublist">
            ${(rot.vizinhas || []).map((v) => `<li>${esc(v)}</li>`).join("")}
          </ul>
          <div class="visit-card-foot">
            <a class="visit-link" href="${esc(rot.maps_url)}" target="_blank" rel="noopener">Abrir rota no Google Maps ↗</a>
          </div>
        </article>
      `);
    }

    if (v18) {
      cardsHtml.push(`
        <article class="visit-card">
          <div class="visit-card-tag accent">🥇 Menor Combo em 1 Loja Só (c/ 18k)</div>
          <h3 class="visit-card-title">${esc(v18.loja_nome)}</h3>
          <p class="visit-card-addr">${esc(v18.endereco)} · <strong>${esc(v18.telefone)}</strong></p>
          <div class="visit-kpi-row">
            <div>
              <span class="visit-kpi-label">Retirando (PIX)</span>
              <strong class="visit-kpi-val mono">${brl(v18.combo_retirando)}</strong>
            </div>
            <div>
              <span class="visit-kpi-label">Com entrega</span>
              <strong class="visit-kpi-val muted mono">${brl(v18.combo_com_frete)}</strong>
            </div>
          </div>
          <p class="visit-card-desc">
            Destaque no Cassete 1 Via 18k ${esc(v18.cassete_marca)} (<span class="mono">${brl(v18.cassete_pix)}</span> no PIX). Peça para zerar o frete retirando na filial ou negociando o pacote de 5 máquinas.
          </p>
          <div class="visit-card-foot">
            <a class="visit-link" href="${esc(v18.maps_url)}" target="_blank" rel="noopener">Abrir no Google Maps ↗</a>
          </div>
        </article>
      `);
    }

    if (comb && comb.combo_18k) {
      const econ18Txt =
        comb.economia_vs_online_18k > 0
          ? `<span class="badge free">Economiza ${brl(comb.economia_vs_online_18k)} vs online</span>`
          : "";
      cardsHtml.push(`
        <article class="visit-card">
          <div class="visit-card-tag green">💰 Economia Máxima Local (2–3 lojas GYN)</div>
          <h3 class="visit-card-title">Tudo em Goiânia até 04/01</h3>
          <div class="visit-kpi-row">
            <div>
              <span class="visit-kpi-label">Pacote c/ 18k</span>
              <strong class="visit-kpi-val mono">${brl(comb.combo_18k)}</strong>
            </div>
            ${
              comb.combo_24k
                ? `<div>
                    <span class="visit-kpi-label">Pacote c/ 24k/22k</span>
                    <strong class="visit-kpi-val mono">${brl(comb.combo_24k)}</strong>
                   </div>`
                : ""
            }
          </div>
          <ul class="visit-sublist">
            ${comb.split_9k ? `<li><strong>2× 9k:</strong> ${esc(comb.split_9k.loja)} (${esc(comb.split_9k.marca)}) — <span class="mono">${brl(comb.split_9k.total_2x)}</span>${comb.split_9k.frete_gratis ? " frete grátis" : ""}</li>` : ""}
            ${comb.split_12k ? `<li><strong>2× 12k:</strong> ${esc(comb.split_12k.loja)} (${esc(comb.split_12k.marca)}) — <span class="mono">${brl(comb.split_12k.total_2x)}</span>${comb.split_12k.frete_gratis ? " frete grátis" : ""}</li>` : ""}
            ${comb.cassete_18k ? `<li><strong>1× 18k:</strong> ${esc(comb.cassete_18k.loja)} (${esc(comb.cassete_18k.marca)}) — <span class="mono">${brl(comb.cassete_18k.preco_pix)}</span> retirando</li>` : ""}
            ${comb.cassete_24k ? `<li><strong>1× 24k/22k:</strong> ${esc(comb.cassete_24k.loja)} (${esc(comb.cassete_24k.marca)}) — <span class="mono">${brl(comb.cassete_24k.preco_pix)}</span> retirando</li>` : ""}
          </ul>
          <div class="visit-card-foot">${econ18Txt}</div>
        </article>
      `);
    }

    cardsEl.innerHTML = cardsHtml.join("");

    const v18Id = v18?.loja_id;
    const v24Id = guia.vencedora_24k?.loja_id;

    tbody.innerHTML = (guia.lojas || [])
      .map((l) => {
        const c18Cell = l.tem_combo_18k
          ? `
            <div class="cell-price mono">
              ${brl(l.combo_18k_retirando)}
              ${l.loja_id === v18Id ? `<span class="badge free" style="margin-left:5px">Menor 18k</span>` : ""}
            </div>
            <div class="cell-detail">
              ${l.frete_gratis ? "Frete grátis p/ 74911-110" : `c/ entrega: <span class="mono">${brl(l.combo_18k_com_frete)}</span>`}
            </div>
            <div class="cell-detail">Cassete: ${esc(l.melhor_18k?.marca || "")} (${brl(l.melhor_18k?.preco_pix)})</div>
          `
          : `<span class="cell-detail">Combo incompleto</span>`;

        const c24Cell = l.tem_combo_24k
          ? `
            <div class="cell-price mono">
              ${brl(l.combo_24k_retirando)}
              ${l.loja_id === v24Id ? `<span class="badge free" style="margin-left:5px">Menor 24k</span>` : ""}
            </div>
            <div class="cell-detail">
              ${l.frete_gratis ? "Frete grátis p/ 74911-110" : `c/ entrega: <span class="mono">${brl(l.combo_24k_com_frete)}</span>`}
            </div>
            <div class="cell-detail">Cassete: ${esc(l.melhor_24k?.marca || "")} (${brl(l.melhor_24k?.preco_pix)})</div>
          `
          : `<span class="cell-detail">Combo incompleto</span>`;

        const splitsCell =
          l.splits_retirando != null
            ? `
              <div class="mono"><strong>${brl(l.splits_retirando)}</strong></div>
              <div class="cell-detail">9k: ${esc(l.melhor_9k?.marca)} ${brl(l.melhor_9k?.preco_pix)} · 12k: ${esc(l.melhor_12k?.marca)} ${brl(l.melhor_12k?.preco_pix)}</div>
            `
            : l.melhor_9k
              ? `<div class="cell-detail">Só 9k: ${esc(l.melhor_9k.marca)} <strong class="mono">${brl(l.melhor_9k.preco_pix)}</strong></div>`
              : l.melhor_12k
                ? `<div class="cell-detail">Só 12k: ${esc(l.melhor_12k.marca)} <strong class="mono">${brl(l.melhor_12k.preco_pix)}</strong></div>`
                : `<span class="cell-detail">—</span>`;

        return `
          <tr class="${l.loja_id === v18Id || l.loja_id === v24Id ? "row-highlight" : ""}">
            <td>
              <strong><a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.loja_nome)}</a></strong>
              <div class="cell-detail">${esc(l.endereco)}</div>
              <div class="cell-detail">
                ${l.telefone ? `<span>${esc(l.telefone)}</span> · ` : ""}
                ${l.maps_url ? `<a class="cell-link" href="${esc(l.maps_url)}" target="_blank" rel="noopener">Mapa ↗</a>` : ""}
              </div>
            </td>
            <td>${c18Cell}</td>
            <td>${c24Cell}</td>
            <td>${splitsCell}</td>
            <td><div class="cell-detail" style="color:var(--text-secondary)">${esc(l.destaque_visita)}</div></td>
          </tr>
        `;
      })
      .join("");
  }

  function renderMarketplaceCompare() {
    const tbody = document.getElementById("mkt-compare-body");
    const dateEl = document.getElementById("mkt-verify-date");
    const noteEl = document.getElementById("mkt-compare-note");
    const mkt = state.data?.comparativo_marketplaces;
    if (!tbody || !mkt) return;

    if (dateEl && mkt.data_verificacao) {
      dateEl.textContent = `Pesquisa manual: ${mkt.data_verificacao}`;
    }
    if (noteEl && mkt.nota) {
      noteEl.textContent = mkt.nota;
    }

    function renderMktCell(entry) {
      if (!entry) return `<span class="cell-detail">—</span>`;
      const cls = entry.destaque ? "mkt-cell-hot" : "";
      const tag = entry.destaque ? `<span class="badge mkt-hot">🔥 Checar frete</span>` : "";
      return `
        <div class="${cls}">
          <div class="mkt-price-line">
            <strong class="mono">${esc(entry.preco_txt)}</strong>
            ${tag}
          </div>
          <div class="cell-detail">${esc(entry.detalhe)}</div>
          <a class="cell-link" href="${esc(entry.url)}" target="_blank" rel="noopener">Abrir anúncio ↗</a>
        </div>
      `;
    }

    const rows = [];
    (mkt.categorias || []).forEach((bloco) => {
      rows.push(`
        <tr class="mkt-group-row">
          <td colspan="5">${esc(bloco.titulo)}</td>
        </tr>
      `);
      (bloco.modelos || []).forEach((m) => {
        const freteTxt = m.frete_radar === 0 ? "Frete GRÁTIS" : `+ frete ${brl(m.frete_radar)}`;
        rows.push(`
          <tr>
            <td>
              <div class="offer-badges" style="margin-bottom:4px">
                <span class="badge brand">${esc(m.marca)}</span>
                <span class="badge accent">Modelo #${m.rank_modelo}</span>
              </div>
              <strong>${esc(m.modelo_label)}</strong>
            </td>
            <td>
              <div class="cell-price mono">${brl(m.preco_radar)}</div>
              <div class="cell-detail">${esc(m.loja_radar)} · ${esc(freteTxt)}</div>
              <div class="cell-detail">Entrega: ${esc(m.prazo_radar || "até 15/01")}</div>
              <a class="cell-link" href="${esc(m.link_radar)}" target="_blank" rel="noopener">Ver no radar ↗</a>
            </td>
            <td>${renderMktCell(m.marketplaces?.mercadolivre)}</td>
            <td>${renderMktCell(m.marketplaces?.magalu)}</td>
            <td>${renderMktCell(m.marketplaces?.carrefour)}</td>
          </tr>
        `);
      });
    });

    tbody.innerHTML = rows.join("");
  }

  async function init() {
    bindEvents();
    try {
      const [latestRes, histRes] = await Promise.all([
        fetch("data/latest.json", { cache: "no-store" }),
        fetch("data/history.json", { cache: "no-store" }).catch(() => null),
      ]);
      if (!latestRes.ok) throw new Error(`HTTP ${latestRes.status}`);
      state.data = await latestRes.json();
      if (histRes && histRes.ok) {
        state.history = await histRes.json();
      }
      renderHeader();
      renderRecordBanner();
      renderCombo();
      renderCasseteCompare();
      renderGynVisitGuide();
      renderMarketplaceCompare();
      renderOffers();
      renderHistory();
      renderStores();
    } catch (err) {
      document.getElementById("offers-list").innerHTML = `
        <div class="empty-state">
          Não foi possível carregar <code>data/latest.json</code> (${esc(err.message)}).
          Execute <code>python3 -m scraper.run</code> ou aguarde a primeira rodada do GitHub Actions.
        </div>
      `;
    }
  }

  init();
})();
