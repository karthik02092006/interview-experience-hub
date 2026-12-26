(() => {
  const sortSelect = document.querySelector("[data-auto-submit='true']");
  if (sortSelect && sortSelect.form) {
    sortSelect.addEventListener("change", () => {
      sortSelect.form.submit();
    });
  }

  const summaryInput = document.getElementById("summary");
  const summaryCounter = document.getElementById("summaryCounter");
  if (summaryInput && summaryCounter) {
    const updateCounter = () => {
      summaryCounter.textContent = `${summaryInput.value.length} / 4000`;
    };
    summaryInput.addEventListener("input", updateCounter);
    updateCounter();
  }

  document.querySelectorAll(".needs-validation").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!form.checkValidity()) {
        event.preventDefault();
        event.stopPropagation();
      }
      form.classList.add("was-validated");
    });
  });
})();
