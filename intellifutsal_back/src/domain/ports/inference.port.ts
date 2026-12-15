import {
    AiApiAnalyzeResponse, AiApiFullRecommendationsResponse, AiApiPhysicalResponse,
    AiApiPositionResponse, AiApiRequest, AiApiTeamAnalyzeResponse, AiApiTeamPhysicalResponse,
    AiApiTeamPositionsResponse, AiApiTeamRequest
} from '../interfaces';


/**
 * Driven port: everything the profiling use case needs from the analytical
 * core. The production adapter speaks HTTP to the Flask microservice; tests
 * substitute an in-memory fake. Nothing behind this port is visible to the
 * domain or application layers.
 */
export interface InferencePort {
    predictPosition(request: AiApiRequest): Promise<AiApiPositionResponse>;
    predictPhysical(request: AiApiRequest): Promise<AiApiPhysicalResponse>;
    analyze(request: AiApiRequest): Promise<AiApiAnalyzeResponse>;
    fullRecommendations(request: AiApiRequest): Promise<AiApiFullRecommendationsResponse>;
    analyzeTeam(request: AiApiTeamRequest): Promise<AiApiTeamAnalyzeResponse>;
    predictTeamPositions(request: AiApiTeamRequest): Promise<AiApiTeamPositionsResponse>;
    predictTeamPhysical(request: AiApiTeamRequest): Promise<AiApiTeamPhysicalResponse>;
}
