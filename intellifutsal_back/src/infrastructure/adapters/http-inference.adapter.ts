import axios, { AxiosInstance } from "axios";
import {
    AiApiAnalyzeResponse, AiApiFullRecommendationsResponse, AiApiPhysicalResponse,
    AiApiPositionResponse, AiApiRequest, AiApiTeamAnalyzeResponse, AiApiTeamPhysicalResponse,
    AiApiTeamPositionsResponse, AiApiTeamRequest
} from '../../domain/interfaces';
import { InferencePort } from '../../domain/ports';


/** Driven adapter: InferencePort over HTTP, against the Flask inference microservice. */
export class HttpInferenceAdapter implements InferencePort {
    private readonly http: AxiosInstance;

    constructor(baseUrl: string | undefined, http?: AxiosInstance) {
        this.http = http ?? axios.create({ baseURL: baseUrl });
    }

    private post = async <T>(path: string, body: unknown): Promise<T> =>
        (await this.http.post<T>(path, body)).data;

    predictPosition = (r: AiApiRequest) => this.post<AiApiPositionResponse>("/predict-position", r);
    predictPhysical = (r: AiApiRequest) => this.post<AiApiPhysicalResponse>("/predict-physical", r);
    analyze = (r: AiApiRequest) => this.post<AiApiAnalyzeResponse>("/analyze", r);
    fullRecommendations = (r: AiApiRequest) => this.post<AiApiFullRecommendationsResponse>("/full-recommendations", r);
    analyzeTeam = (r: AiApiTeamRequest) => this.post<AiApiTeamAnalyzeResponse>("/team/analyze", r);
    predictTeamPositions = (r: AiApiTeamRequest) => this.post<AiApiTeamPositionsResponse>("/team/predict-positions", r);
    predictTeamPhysical = (r: AiApiTeamRequest) => this.post<AiApiTeamPhysicalResponse>("/team/predict-physical", r);
}
