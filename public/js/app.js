function showError(message) {
    const existing = document.querySelector(".toast");
    if (existing) existing.remove();
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
}

function formatDate(value) {
    if (!value) return "-";
    const date = new Date(value);
    return Number.isNaN(date.getTime())
        ? String(value)
        : date.toLocaleString();
}

function escapeHtml(value) {
    const element = document.createElement("span");
    element.textContent = value == null ? "" : String(value);
    return element.innerHTML;
}

function formatWaitTime(seconds) {
    if (seconds == null) return "unavailable until service-time data is collected";
    if (seconds < 60) return "less than 1 min";

    const minutes = Math.ceil(seconds / 60);
    if (minutes < 60) return `about ${minutes} min`;

    const hours = Math.floor(minutes / 60);
    const remainingMinutes = minutes % 60;
    return remainingMinutes
        ? `about ${hours} hr ${remainingMinutes} min`
        : `about ${hours} hr`;
}
