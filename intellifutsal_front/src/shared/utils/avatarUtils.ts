/**
 * Builds an initials avatar locally as an SVG data URI.
 *
 * Athlete names are personal data (Colombian Law 1581/2012); generating the
 * avatar in the browser avoids sending them to a third-party image service.
 */
export function initialsAvatar(name: string, background = "#ea580c", color = "#ffffff"): string {
    const initials =
        (name ?? "")
            .trim()
            .split(/\s+/)
            .filter(Boolean)
            .slice(0, 2)
            .map((part) => part.charAt(0).toUpperCase())
            .join("") || "?";
    const escaped = initials.replace(/[&<>"']/g, "");
    const svg =
        `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">` +
        `<rect width="128" height="128" fill="${background}"/>` +
        `<text x="50%" y="50%" dy=".35em" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" ` +
        `font-size="52" font-weight="600" fill="${color}">${escaped}</text></svg>`;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}
