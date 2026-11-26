/* Auth page helpers: password visibility toggle + live hints (register). */

"use strict";

document.addEventListener("DOMContentLoaded", () => {
    // --- password visibility toggles --------------------------------------
    document.querySelectorAll(".toggle-pass").forEach((btn) => {
        btn.addEventListener("click", () => {
            const input = document.getElementById(btn.dataset.target);
            if (!input) return;
            const show = input.type === "password";
            input.type = show ? "text" : "password";
            btn.classList.toggle("shown", show);
            btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
        });
    });

    // --- register: live password + match hints -----------------------------
    const pass = document.getElementById("password");
    const passHint = document.getElementById("passHint");
    if (pass && passHint) {
        const update = () => passHint.classList.toggle("ok", pass.value.length >= 6);
        pass.addEventListener("input", update);
        update();
    }

    const confirm = document.getElementById("confirm_password");
    const matchHint = document.getElementById("matchHint");
    if (confirm && matchHint && pass) {
        const update = () => {
            const same = confirm.value.length > 0 && confirm.value === pass.value;
            matchHint.classList.toggle("ok", same);
            matchHint.classList.toggle("bad", confirm.value.length > 0 && !same);
        };
        confirm.addEventListener("input", update);
        update();
    }
});
