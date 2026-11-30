const root = document.documentElement;
try { root.dataset.bsTheme = localStorage.getItem("library-theme") || "light"; } catch {}
document.querySelector("[data-theme]")?.addEventListener("click", () => {
    root.dataset.bsTheme = root.dataset.bsTheme === "dark" ? "light" : "dark";
    try { localStorage.setItem("library-theme", root.dataset.bsTheme); } catch {}
});
document.querySelector("[data-nav]")?.addEventListener("click", (event) => {
    event.currentTarget.setAttribute("aria-expanded", document.getElementById("nav").classList.toggle("open"));
});
document.querySelectorAll("aside nav a").forEach((link) => {
    if (link.pathname === location.pathname) link.setAttribute("aria-current", "page");
});
function styleForms(scope) {
    scope.querySelectorAll(".styled input:not([type=hidden]), .styled select, .styled textarea").forEach((field) => {
        field.classList.add(field.type === "checkbox" ? "form-check-input" : field.tagName === "SELECT" ? "form-select" : "form-control");
        if (field.type !== "password") return;
        const group = document.createElement("div");
        group.className = "input-group";
        field.before(group);
        group.append(field);
        const button = document.createElement("button");
        button.type = "button";
        button.className = "btn btn-outline-secondary";
        button.setAttribute("aria-controls", field.id);
        const icon = document.createElement("i");
        icon.setAttribute("aria-hidden", "true");
        button.append(icon);
        const update = () => {
            const visible = field.type === "text";
            button.setAttribute("aria-label", visible ? "Ẩn mật khẩu" : "Hiện mật khẩu");
            button.setAttribute("aria-pressed", String(visible));
            icon.className = visible ? "bi bi-eye-slash" : "bi bi-eye";
        };
        update();
        button.onclick = () => { field.type = field.type === "password" ? "text" : "password"; update(); };
        group.append(button);
    });
}
styleForms(document);
const loading = document.querySelector("[data-loading]");
document.addEventListener("submit", (event) => {
    if (event.target.dataset.confirm && !window.confirm(event.target.dataset.confirm)) {
        event.preventDefault();
        return;
    }
    if (event.target.method.toLowerCase() === "post") loading.hidden = false;
});
window.addEventListener("pageshow", () => { loading.hidden = true; });
document.querySelectorAll("[data-form-modal]").forEach((link) => {
    link.addEventListener("click", async (event) => {
        if (!window.bootstrap || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        loading.hidden = false;
        try {
            const response = await fetch(link.href);
            const page = new DOMParser().parseFromString(await response.text(), "text/html");
            const form = page.querySelector(".form-panel form");
            if (!response.ok || response.redirected || !form) throw new Error();
            const modal = document.createElement("div");
            modal.className = "modal fade";
            modal.tabIndex = -1;
            modal.setAttribute("aria-label", link.textContent.trim());
            modal.innerHTML = '<div class="modal-dialog modal-dialog-scrollable"><div class="modal-content"><div class="modal-header"><h2 class="mb-0"></h2><button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Đóng"></button></div><div class="modal-body"></div></div></div>';
            modal.querySelector("h2").textContent = page.querySelector("h1").textContent;
            form.action = link.href;
            modal.querySelector(".modal-body").append(form);
            document.body.append(modal);
            styleForms(modal);
            const instance = new bootstrap.Modal(modal);
            modal.addEventListener("hidden.bs.modal", () => { instance.dispose(); modal.remove(); link.focus(); }, {once: true});
            instance.show();
        } catch { location.assign(link.href); }
        finally { loading.hidden = true; }
    });
});
if (window.Chart) document.querySelectorAll("[data-chart]").forEach((canvas) => {
    const source = JSON.parse(document.getElementById(canvas.dataset.chart).textContent);
    const type = canvas.dataset.kind;
    new Chart(canvas, {
        type,
        data: {labels: source.labels, datasets: [{data: source.values, backgroundColor: ["#3568e9","#e75467","#a3afc1"], borderColor: "#3568e9", tension: .25}]},
        options: {maintainAspectRatio: false, plugins: {legend: {display: type === "doughnut"}}}
    });
});
const poll = document.querySelector("[data-poll]");
if (poll) setInterval(async () => {
    try {
        const response = await fetch(poll.dataset.poll, {cache: "no-store"});
        if (response.ok && !response.redirected && !(await response.json()).active) location.reload();
    } catch {}
}, 3500);