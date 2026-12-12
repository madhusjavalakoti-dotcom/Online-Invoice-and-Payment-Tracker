(() => {
    const sidebar = document.getElementById("sidebar");
    const toggle = document.getElementById("sidebarToggle");
    const backdrop = document.getElementById("sidebarBackdrop");

    const closeSidebar = () => {
        if (!sidebar || !backdrop) return;
        sidebar.classList.remove("open");
        backdrop.classList.remove("visible");
    };

    if (sidebar && toggle && backdrop) {
        toggle.addEventListener("click", () => {
            sidebar.classList.toggle("open");
            backdrop.classList.toggle("visible");
        });
        backdrop.addEventListener("click", closeSidebar);
        sidebar.querySelectorAll("a").forEach(link => link.addEventListener("click", closeSidebar));
    }

    const form = document.getElementById("transactionForm");
    const kindSelect = document.getElementById("transactionKind");
    const categorySelect = document.getElementById("transactionCategory");
    if (!form || !kindSelect || !categorySelect) return;

    const paymentFields = document.querySelectorAll(".payment-only");
    const referenceField = document.querySelector(".reference-field");
    const categoryError = document.createElement("div");
    categoryError.className = "field-error";
    categoryError.setAttribute("role", "alert");
    categoryError.hidden = true;
    categorySelect.insertAdjacentElement("afterend", categoryError);

    const updateFields = () => {
        const isPayment = kindSelect.value === "payment";
        const isPaymentOrIncome = isPayment || kindSelect.value === "income";
        paymentFields.forEach(field => { field.hidden = !isPayment; });
        if (referenceField) referenceField.hidden = !isPaymentOrIncome;
    };

    kindSelect.addEventListener("change", async () => {
        updateFields();
        categorySelect.disabled = true;
        categoryError.hidden = true;
        try {
            const url = new URL(form.dataset.categoriesUrl, window.location.origin);
            url.searchParams.set("kind", kindSelect.value);
            const response = await fetch(url, { headers: { Accept: "application/json" } });
            if (!response.ok) throw new Error("Could not load categories for this transaction type.");
            const categories = await response.json();
            categorySelect.replaceChildren();
            categories.forEach(category => {
                const option = document.createElement("option");
                option.value = category.id;
                option.textContent = category.name;
                categorySelect.append(option);
            });
            categoryError.hidden = categories.length > 0;
            if (!categories.length) categoryError.textContent = "No categories are available for this type.";
        } catch (error) {
            categoryError.textContent = error.message || "Could not load categories. Please try again.";
            categoryError.hidden = false;
        } finally {
            categorySelect.disabled = false;
        }
    });

    updateFields();
})();
