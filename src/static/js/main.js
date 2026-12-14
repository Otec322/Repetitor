// Интерактивные улучшения интерфейса «НаставникПро»
document.addEventListener("DOMContentLoaded", () => {
  // Автоподстановка даты завтрашнего дня в форму бронирования урока
  const dateInput = document.querySelector('input[name="scheduled_date"]');
  if (dateInput && !dateInput.value) {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    dateInput.value = d.toISOString().slice(0, 10);
  }
});
