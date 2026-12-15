import {
    AiApiAnalyzeResponse, AiApiFullRecommendationsResponse, AiApiPhysicalResponse,
    AiApiPositionResponse, AiApiTeamAnalyzeResponse, AiApiTeamPhysicalResponse,
    AiApiTeamPositionsResponse, PlayerResponse
} from '../../domain/interfaces';
import { AthleteDirectoryPort, InferencePort, ProfileStorePort } from '../../domain/ports';
import { BadRequestException } from '../../domain/exceptions';
import {
    AI_SERVICE_ANALYTICS_PREDICTION_ERROR, AI_SERVICE_PHYSICAL_PREDICTION_ERROR,
    AI_SERVICE_PLAYER_WITHOUT_COMPLETE_DATA_PREDICTION_ERROR, AI_SERVICE_POSITION_PREDICTION_ERROR,
    AI_SERVICE_RECOMMENDATIONS_PREDICTION_ERROR, AI_SERVICE_TEAM_PHYSICAL_PREDICTION_ERROR,
    AI_SERVICE_TEAM_PLAYERS_WITHOUT_COMPLETE_DATA_PREDICTION_ERROR, AI_SERVICE_TEAM_POSITION_PREDICTION_ERROR,
    AI_SERVICE_TEAM_WITHOUT_PLAYERS_PREDICTION_ERROR
} from '../../core/utilities/messages.utility';
import { AiApiMapper } from '../mappers/ai-api.mapper';
import { IAiApiService } from '../services/ai-api.service.interface';


/** The ten field measurements the analytical core requires for every athlete. */
export const REQUIRED_MEASUREMENTS = [
    "age", "weight", "height", "bmi", "highJump", "rightUnipodalJump",
    "leftUnipodalJump", "bipodalJump", "thirtyMetersTime", "thousandMetersTime"
] as const;

/**
 * Profiling use case (application core of the hexagon).
 *
 * Validates that an athlete's record is complete, asks the analytical core for
 * a profile through the InferencePort, and records the returned profile
 * through the ProfileStorePort. It depends only on domain ports: no HTTP
 * client, ORM or framework is imported here, so the use case is exercised in
 * isolation by test/profiling.use-case.test.ts.
 */
export class ProfilingUseCase implements IAiApiService {
    constructor(
        private readonly inference: InferencePort,
        private readonly athletes: AthleteDirectoryPort,
        private readonly profiles: ProfileStorePort,
    ) {}

    public predictPosition = async (playerId: number): Promise<AiApiPositionResponse> => {
        const player = await this.completePlayer(playerId);
        const response = await this.call(() => this.inference.predictPosition(AiApiMapper.toRequest(player)),
            AI_SERVICE_POSITION_PREDICTION_ERROR);
        await this.profiles.assignProfile(playerId, response.clusterName);
        return response;
    }

    public predictPhysical = async (playerId: number): Promise<AiApiPhysicalResponse> => {
        const player = await this.completePlayer(playerId);
        const response = await this.call(() => this.inference.predictPhysical(AiApiMapper.toRequest(player)),
            AI_SERVICE_PHYSICAL_PREDICTION_ERROR);
        await this.profiles.assignProfile(playerId, response.clusterName);
        return response;
    }

    public analyzePrediction = async (playerId: number): Promise<AiApiAnalyzeResponse> => {
        const player = await this.completePlayer(playerId);
        return this.call(() => this.inference.analyze(AiApiMapper.toRequest(player)),
            AI_SERVICE_ANALYTICS_PREDICTION_ERROR);
    }

    public fullRecommendationsPrediction = async (playerId: number): Promise<AiApiFullRecommendationsResponse> => {
        const player = await this.completePlayer(playerId);
        return this.call(() => this.inference.fullRecommendations(AiApiMapper.toRequest(player)),
            AI_SERVICE_RECOMMENDATIONS_PREDICTION_ERROR);
    }

    public analyzeTeamPrediction = async (teamId: number): Promise<AiApiTeamAnalyzeResponse> => {
        const request = await this.completeTeamRequest(teamId);
        return this.call(() => this.inference.analyzeTeam(request), AI_SERVICE_ANALYTICS_PREDICTION_ERROR);
    }

    public predictTeamPositions = async (teamId: number): Promise<AiApiTeamPositionsResponse> => {
        const request = await this.completeTeamRequest(teamId);
        const response = await this.call(() => this.inference.predictTeamPositions(request),
            AI_SERVICE_TEAM_POSITION_PREDICTION_ERROR);
        await Promise.all(response.results.map(r => this.profiles.assignProfile(r.playerId, r.clusterName)));
        return response;
    }

    public predictTeamPhysical = async (teamId: number): Promise<AiApiTeamPhysicalResponse> => {
        const request = await this.completeTeamRequest(teamId);
        const response = await this.call(() => this.inference.predictTeamPhysical(request),
            AI_SERVICE_TEAM_PHYSICAL_PREDICTION_ERROR);
        await Promise.all(response.results.map(r => this.profiles.assignProfile(r.playerId, r.clusterName)));
        return response;
    }

    // ------------------------------------------------------------------ rules
    public static missingMeasurements = (player: PlayerResponse): string[] => {
        const record = AiApiMapper.toRequest(player) as unknown as Record<string, unknown>;
        return REQUIRED_MEASUREMENTS.filter(f => record[f] === undefined || record[f] === null
            || Number.isNaN(record[f] as number));
    }

    private completePlayer = async (playerId: number): Promise<PlayerResponse> => {
        const player = await this.athletes.findPlayer(playerId);
        const missing = ProfilingUseCase.missingMeasurements(player);
        if (missing.length > 0) {
            throw new BadRequestException(`${ AI_SERVICE_PLAYER_WITHOUT_COMPLETE_DATA_PREDICTION_ERROR }${ missing.join(", ") }`);
        }
        return player;
    }

    private completeTeamRequest = async (teamId: number) => {
        const teamName = await this.athletes.findTeamName(teamId);
        const players = await this.athletes.findTeamPlayers(teamId);
        if (!players || players.length === 0) throw new BadRequestException(AI_SERVICE_TEAM_WITHOUT_PLAYERS_PREDICTION_ERROR);

        const incomplete = players
            .filter(p => ProfilingUseCase.missingMeasurements(p).length > 0)
            .map(p => `${ p.firstName ?? "Jugador" } ${ p.lastName ?? "" }`.trim());
        if (incomplete.length > 0) {
            throw new BadRequestException(`${ AI_SERVICE_TEAM_PLAYERS_WITHOUT_COMPLETE_DATA_PREDICTION_ERROR }${ incomplete.join(", ") }`);
        }
        return AiApiMapper.toTeamRequest(players, teamName);
    }

    /** Any failure of the analytical core surfaces as a single, user-facing error. */
    private call = async <T>(operation: () => Promise<T>, message: string): Promise<T> => {
        try {
            return await operation();
        } catch {
            throw new BadRequestException(message);
        }
    }
}
