import type { AiApiRequest } from "./ai-api.request";

export interface AiApiAnalyzeResponse {
    analysis: string;
    physicalCategory: number;
    physicalName: string;
    positionCategory: number;
    positionName: string;
    generalAnalysis: string;
    strengths: string[];
    weaknesses: string[];
    trainingRecommendations: string[];
    performanceProfile: string;
    rawAnalysis: string;
    rawFeatures: AiApiRequest;
    success: boolean;
    /** "rules" when the language model is unavailable and the knowledge layer is shown verbatim. */
    narrativeSource?: "llm" | "rules";
    notice?: string;
};