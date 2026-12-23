document.addEventListener("DOMContentLoaded", () => {
  const dateInput = document.querySelector('input[name="scheduled_date"]');
  if (dateInput && !dateInput.value) {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    dateInput.value = d.toISOString().slice(0, 10);
  }

  document.querySelectorAll("[data-currency-form]").forEach((currencyForm) => {
    const currencyOutput = currencyForm.parentElement.querySelector("[data-currency-output]");
    if (!currencyOutput) return;
    currencyForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const tutorId = currencyForm.dataset.tutorId || "";
      const requestId = currencyForm.dataset.requestId || "";
      const select = currencyForm.querySelector('select[name="currency"]');
      const currency = select ? select.value : "USD";
      const pageParams = new URLSearchParams(window.location.search);
      const apiMode = pageParams.get("api_mode") || "";

      const params = new URLSearchParams({ currency });
      if (tutorId) params.set("tutor_id", tutorId);
      else if (requestId) params.set("request_id", requestId);
      if (apiMode) params.set("mode", apiMode);

      currencyOutput.innerHTML = '<div class="currency-hint">Запрашиваем актуальный курс валют...</div>';

      try {
        const res = await fetch(`/api/currency/convert?${params.toString()}`, {
          headers: { Accept: "application/json" },
        });
        const data = await res.json();

        if (res.ok && data.ok) {
          const demoBadge = data.is_demo
            ? ' <span class="badge badge-amber" style="margin-left:6px;">Учебный пример</span>'
            : "";
          const converted = Number(data.converted).toFixed(2);
          const rate = Number(data.rate).toFixed(2);
          currencyOutput.innerHTML = `
            <div class="currency-result">
              <div class="currency-result-main">
                ≈ ${converted} ${data.symbol} / ч${demoBadge}
              </div>
              <div class="currency-result-meta">
                Курс: 1 ${data.currency} = ${rate} ₽ (${data.rate_date}) · ${data.source_label}
              </div>
            </div>
          `;
        } else {
          const errText = data.error || data.detail || "Сервис временно недоступен.";
          currencyOutput.innerHTML = `
            <div class="currency-error" role="alert">
              <strong>Не удалось получить курс валюты.</strong> ${errText}
              <div style="margin-top:4px;">Основная стоимость в рублях и запись на занятие работают в обычном режиме.</div>
            </div>
          `;
        }
      } catch {
        currencyOutput.innerHTML = `
          <div class="currency-error" role="alert">
            <strong>Не удалось получить курс валюты.</strong> Ошибка соединения с сервером.
            <div style="margin-top:4px;">Основная стоимость в рублях и запись на занятие работают в обычном режиме.</div>
          </div>
        `;
      }
    });
  });
});
