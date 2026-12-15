/**
 * Unit tests of the profiling use case. Every driven port is replaced by an
 * in-memory fake: no PostgreSQL, no Flask service and no network are involved.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { ProfilingUseCase } from "../src/application/use-cases/profiling.use-case";
import { AthleteDirectoryPort, InferencePort, ProfileStorePort } from "../src/domain/ports";
import { AiApiRequest, AiApiTeamRequest, PlayerResponse } from "../src/domain/interfaces";
import { BadRequestException } from "../src/domain/exceptions";

const athlete = (id: number, overrides: Partial<PlayerResponse> = {}): PlayerResponse => ({
    id, firstName: `P${ String(id).padStart(2, "0") }`, lastName: "", birthDate: new Date("2005-01-15"),
    age: 21, weight: 78.6, height: 1.79, bmi: 24.5, highJump: 0.64, rightUnipodalJump: 1.88,
    leftUnipodalJump: 2.06, bipodalJump: 2.42, thirtyMetersTime: 4.2, thousandMetersTime: 229,
    position: "WINGER", status: true, createdAt: new Date(), credentialId: id, ...overrides,
}) as PlayerResponse;

class FakeInference implements InferencePort {
    calls: string[] = [];
    constructor(private readonly fail = false) {}
    private answer = async <T>(name: string, body: T): Promise<any> => {
        this.calls.push(name);
        if (this.fail) throw new Error("connection refused");
        return body;
    }
    predictPosition = (r: AiApiRequest) => this.answer("position", { clusterId: 0, clusterName: "Perfil para posición 'Ala'" });
    predictPhysical = (r: AiApiRequest) => this.answer("physical", { clusterId: 0, clusterName: "Jugador con alta explosividad y capacidad de salto" });
    analyze = (r: AiApiRequest) => this.answer("analyze", { analysis: "ok" });
    fullRecommendations = (r: AiApiRequest) => this.answer("full", { recommendations: [] });
    analyzeTeam = (r: AiApiTeamRequest) => this.answer("team-analyze", { teamName: r.teamName });
    predictTeamPositions = (r: AiApiTeamRequest) => this.answer("team-positions",
        { results: r.players.map(p => ({ playerId: p.id, clusterId: 0, clusterName: "Ala" })) });
    predictTeamPhysical = (r: AiApiTeamRequest) => this.answer("team-physical",
        { results: r.players.map(p => ({ playerId: p.id, clusterId: 4, clusterName: "Ágil" })) });
}

class FakeAthletes implements AthleteDirectoryPort {
    constructor(private readonly roster: PlayerResponse[]) {}
    findPlayer = async (id: number) => this.roster.find(p => p.id === id)!;
    findTeamPlayers = async (_teamId: number) => this.roster;
    findTeamName = async (_teamId: number) => "USB Cali";
}

class FakeProfiles implements ProfileStorePort {
    assigned: Array<[number, string]> = [];
    assignProfile = async (playerId: number, name: string) => { this.assigned.push([playerId, name]); };
}

const build = (roster: PlayerResponse[], fail = false) => {
    const inference = new FakeInference(fail), profiles = new FakeProfiles();
    return { useCase: new ProfilingUseCase(inference, new FakeAthletes(roster), profiles), inference, profiles };
};

test("a complete record is profiled and the returned profile is stored", async () => {
    const { useCase, inference, profiles } = build([athlete(12)]);
    const r = await useCase.predictPhysical(12);
    assert.equal(r.clusterId, 0);
    assert.deepEqual(inference.calls, ["physical"]);
    assert.deepEqual(profiles.assigned, [[12, "Jugador con alta explosividad y capacidad de salto"]]);
});

test("an incomplete record is rejected before the analytical core is called", async () => {
    const { useCase, inference, profiles } = build([athlete(3, { highJump: null, thousandMetersTime: null })]);
    await assert.rejects(useCase.predictPosition(3), (e: unknown) =>
        e instanceof BadRequestException && /highJump, thousandMetersTime/.test((e as Error).message));
    assert.equal(inference.calls.length, 0);
    assert.equal(profiles.assigned.length, 0);
});

test("a failure of the analytical core becomes a user-facing error and nothing is stored", async () => {
    const { useCase, profiles } = build([athlete(1)], true);
    await assert.rejects(useCase.predictPhysical(1), BadRequestException);
    assert.equal(profiles.assigned.length, 0);
});

test("squad profiling stores one profile per athlete", async () => {
    const { useCase, profiles } = build([athlete(1), athlete(2), athlete(3)]);
    const r = await useCase.predictTeamPhysical(7);
    assert.equal(r.results.length, 3);
    assert.deepEqual(profiles.assigned.map(a => a[0]).sort(), [1, 2, 3]);
});

test("a squad with any incomplete record is rejected and the athlete is named", async () => {
    const { useCase, inference } = build([athlete(1), athlete(2, { bmi: null })]);
    await assert.rejects(useCase.predictTeamPositions(7), (e: unknown) => /P02/.test((e as Error).message));
    assert.equal(inference.calls.length, 0);
});

test("an empty squad is rejected", async () => {
    const { useCase } = build([]);
    await assert.rejects(useCase.analyzeTeamPrediction(7), BadRequestException);
});

test("narrative analysis does not store a profile", async () => {
    const { useCase, profiles } = build([athlete(5)]);
    await useCase.analyzePrediction(5);
    assert.equal(profiles.assigned.length, 0);
});
