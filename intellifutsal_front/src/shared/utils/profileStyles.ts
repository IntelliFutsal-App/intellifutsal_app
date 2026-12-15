/**
 * One visual code per physical profile and per suggested role, shared by the
 * charts and the court view so that colour is never the only cue.
 * Profile ids follow PhysicalCondition in the AI service.
 */
export const PROFILE_STYLES: Record<number, { code: string; name: string; hex: string }> = {
    0: { code: "E", name: "Explosivo", hex: "#f97316" },
    1: { code: "B", name: "Balanceado", hex: "#3b82f6" },
    2: { code: "R", name: "Resistente", hex: "#22c55e" },
    3: { code: "P", name: "Poderoso", hex: "#a855f7" },
    4: { code: "Á", name: "Ágil", hex: "#06b6d4" },
};

export const ROLE_STYLES: Record<string, { code: string; name: string; hex: string }> = {
    GOALKEEPER: { code: "POR", name: "Portero", hex: "#b45309" },
    FIXO: { code: "CIE", name: "Cierre (poste)", hex: "#0f766e" },
    WINGER: { code: "ALA", name: "Ala", hex: "#4f46e5" },
    PIVOT: { code: "PIV", name: "Pívot", hex: "#be185d" },
};
