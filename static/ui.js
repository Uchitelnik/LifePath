/* LifePath global UI micro-interactions (all pages).
   - Material-style ripple on every clickable control
   Loaded from base.html before page-specific scripts. */

"use strict";

(function () {
    const RIPPLE_TARGETS = ".btn, .btn-del, .plan-load, .file-drop, .toggle-pass, .step-chip";

    function spawnRipple(target, clientX, clientY) {
        const rect = target.getBoundingClientRect();
        const size = Math.max(rect.width, rect.height) * 1.25;
        const ripple = document.createElement("span");
        ripple.className = "ripple";
        ripple.style.width = ripple.style.height = size + "px";
        ripple.style.left = clientX - rect.left - size / 2 + "px";
        ripple.style.top = clientY - rect.top - size / 2 + "px";
        target.appendChild(ripple);
        ripple.addEventListener("animationend", () => ripple.remove());
    }

    document.addEventListener(
        "click",
        (event) => {
            const target = event.target.closest(RIPPLE_TARGETS);
            if (!target || target.disabled) return;
            spawnRipple(target, event.clientX, event.clientY);
        },
        { passive: true }
    );

    // Keep the file-drop area usable from the keyboard (Enter / Space).
    document.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        const drop = event.target.closest(".file-drop");
        if (!drop) return;
        event.preventDefault();
        const input = document.getElementById(drop.getAttribute("for") || "");
        if (input) input.click();
    });
})();
