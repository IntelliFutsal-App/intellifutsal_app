import { useMemo } from "react";
import { PlayerMarker, PROFILE_LEGEND, ROLE_LEGEND } from "./PlayerMarker";
import type { PlayerFieldData } from "@features/ai-module";
import { FutsalSvg } from "@shared/ui";
import { canonicalRole } from "@shared/utils/positionUtils";

interface FutsalFieldProps {
    players: PlayerFieldData[];
    onPlayerClick?: (player: PlayerFieldData) => void;
}

const extractPositionFromDescription = (description: string): string => {
    const role = canonicalRole(description);
    if (role === "GOALKEEPER") return "PORTERO";
    if (role === "FIXO") return "POSTE";
    if (role === "PIVOT") return "PIVOT";
    if (role === "WINGER") return "ALA";
    return "";
};

/**
 * Non-overlapping slots per role (percent of the court). Every athlete gets
 * a slot of its own, so a squad of 12 always shows 12 markers.
 */
const ROLE_SLOTS: Record<string, Array<{ x: number; y: number }>> = {
    PORTERO: [{ x: 8, y: 50 }, { x: 8, y: 30 }, { x: 8, y: 70 }],
    POSTE: [{ x: 22, y: 50 }, { x: 22, y: 28 }, { x: 22, y: 72 }, { x: 28, y: 39 }, { x: 28, y: 61 }],
    ALA: [
        { x: 36, y: 16 }, { x: 36, y: 84 }, { x: 44, y: 28 }, { x: 44, y: 72 },
        { x: 52, y: 16 }, { x: 52, y: 84 }, { x: 36, y: 50 }, { x: 60, y: 28 }, { x: 60, y: 72 },
    ],
    PIVOT: [{ x: 64, y: 50 }, { x: 72, y: 36 }, { x: 72, y: 64 }, { x: 80, y: 50 }],
    "": [{ x: 88, y: 20 }, { x: 88, y: 40 }, { x: 88, y: 60 }, { x: 88, y: 80 }],
};

const fallbackSlot = (role: string, index: number) => {
    const slots = ROLE_SLOTS[role] ?? ROLE_SLOTS[""];
    const base = slots[index % slots.length];
    const ring = Math.floor(index / slots.length);
    return { x: Math.min(95, base.x + 4 * ring), y: Math.min(95, base.y + 6 * ring) };
};

export const FutsalField = ({ players, onPlayerClick }: FutsalFieldProps) => {
    const positionedPlayers = useMemo(() => {
        const byRole: Record<string, PlayerFieldData[]> = {};
        [...players]
            .sort((a, b) => String(a.name).localeCompare(String(b.name), "es", { numeric: true }))
            .forEach((player) => {
                const role = player.position?.clusterName
                    ? extractPositionFromDescription(player.position.clusterName)
                    : "";
                (byRole[role] ??= []).push(player);
            });

        const placed: Array<PlayerFieldData & { finalCoords: { x: number; y: number } }> = [];
        Object.entries(byRole).forEach(([role, group]) => {
            group.forEach((player, index) => {
                placed.push({ ...player, finalCoords: fallbackSlot(role, index) });
            });
        });
        return placed;
    }, [players]);

    return (
        <div className="relative w-full bg-linear-to-br from-green-600 to-green-700 rounded-2xl shadow-2xl overflow-hidden">
            <div className="relative w-full" style={{ paddingBottom: '56%' }}>
                {/* Field markings */}
                <FutsalSvg />

                {/* Grass pattern overlay */}
                <div className="absolute inset-0 opacity-10">
                    <div className="w-full h-full" style={{
                        backgroundImage: `repeating-linear-gradient(
                            90deg,
                            transparent,
                            transparent 3%,
                            rgba(0,0,0,0.1) 3%,
                            rgba(0,0,0,0.1) 6%
                        )`,
                    }} />
                </div>

                {/* Players */}
                <div className="absolute inset-0">
                    {positionedPlayers.map((player) => (
                        <PlayerMarker
                            key={player.id}
                            player={player}
                            position={player.finalCoords}
                            onClick={() => onPlayerClick?.(player)}
                        />
                    ))}
                </div>
            </div>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 bg-white/95 text-[11px] sm:text-xs text-gray-700">
                <span className="font-semibold">Perfil físico:</span>
                {PROFILE_LEGEND.map((p) => (
                    <span key={p.code} className="flex items-center gap-1">
                        <span className={`inline-flex w-5 h-5 rounded-full ${p.bg} text-white font-bold items-center justify-center text-[10px]`}>{p.code}</span>
                        {p.name}
                    </span>
                ))}
                <span className="font-semibold ml-2">Rol sugerido:</span>
                {ROLE_LEGEND.map((r) => (
                    <span key={r.code} className="flex items-center gap-1">
                        <span className="inline-flex px-1.5 h-5 rounded-full bg-white border-2 border-gray-300 font-bold items-center text-[10px]">{r.code}</span>
                        {r.name}
                    </span>
                ))}
            </div>
        </div>
    );
};
