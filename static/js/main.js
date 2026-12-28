/**
 * main.js - Beginner-friendly frontend interactions for CampusConnect.
 * In Step 2, handles mobile navigation toggle and dismissing flash alerts.
 */

document.addEventListener("DOMContentLoaded", () => {
    // 1. Mobile navbar hamburger toggle
    const navToggle = document.getElementById("navToggle");
    const navLinks = document.getElementById("navLinks");

    if (navToggle && navLinks) {
        navToggle.addEventListener("click", () => {
            const isOpen = navLinks.classList.toggle("open");
            navToggle.setAttribute("aria-expanded", String(isOpen));
        });
    }

    // 2. Allow closing Flask flash alert banners
    const closeButtons = document.querySelectorAll(".alert-close");
    closeButtons.forEach((btn) => {
        btn.addEventListener("click", () => {
            const alertBox = btn.closest(".alert");
            if (alertBox) {
                alertBox.remove();
            }
        });
    });

    // 3. Client-side password match check on the registration form
    const registerForm = document.getElementById("registerForm");
    if (registerForm) {
        registerForm.addEventListener("submit", (event) => {
            const passwordInput = document.getElementById("password");
            const confirmInput = document.getElementById("confirm_password");

            if (passwordInput && confirmInput && passwordInput.value !== confirmInput.value) {
                event.preventDefault();
                confirmInput.setCustomValidity("Passwords do not match.");
                confirmInput.reportValidity();
            } else if (confirmInput) {
                confirmInput.setCustomValidity("");
            }
        });

        const confirmInput = document.getElementById("confirm_password");
        if (confirmInput) {
            confirmInput.addEventListener("input", () => {
                confirmInput.setCustomValidity("");
            });
        }
    }

    // 4. Live image preview on the Report Lost/Found Item page
    const imageInput = document.getElementById("itemImageInput");
    const previewWrapper = document.getElementById("imagePreviewWrapper");
    const previewImg = document.getElementById("imagePreviewImg");
    const clearImageBtn = document.getElementById("clearImageBtn");

    if (imageInput && previewWrapper && previewImg) {
        imageInput.addEventListener("change", () => {
            const file = imageInput.files && imageInput.files[0];
            if (!file) {
                previewWrapper.classList.add("hidden");
                previewImg.src = "#";
                return;
            }

            const reader = new FileReader();
            reader.onload = (e) => {
                previewImg.src = e.target.result;
                previewWrapper.classList.remove("hidden");
            };
            reader.readAsDataURL(file);
        });

        if (clearImageBtn) {
            clearImageBtn.addEventListener("click", () => {
                imageInput.value = "";
                previewImg.src = "#";
                previewWrapper.classList.add("hidden");
            });
        }
    }

    // 5. Auto-submit search form when dropdown filters change
    const searchForm = document.getElementById("searchForm");
    if (searchForm) {
        const autoFilterSelects = searchForm.querySelectorAll("select");
        autoFilterSelects.forEach((selectEl) => {
            selectEl.addEventListener("change", () => {
                searchForm.submit();
            });
        });
    }

    // 6. Confirmation dialog for admin delete/reject buttons
    const confirmButtons = document.querySelectorAll("[data-confirm]");
    confirmButtons.forEach((btn) => {
        btn.addEventListener("click", (event) => {
            const message = btn.getAttribute("data-confirm");
            if (message && !window.confirm(message)) {
                event.preventDefault();
            }
        });
    });
});
