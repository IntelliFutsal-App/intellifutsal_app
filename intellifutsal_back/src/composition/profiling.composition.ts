import { IAiApiService } from '../application/services/ai-api.service.interface';
import { ProfilingUseCase } from '../application/use-cases/profiling.use-case';
import { AthleteDirectoryAdapter, HttpInferenceAdapter, ProfileStoreAdapter } from '../infrastructure/adapters';


/**
 * Composition root of the profiling use case: the only place where the
 * application core is wired to concrete adapters.
 */
export const buildProfilingService = (): IAiApiService =>
    new ProfilingUseCase(
        new HttpInferenceAdapter(process.env.AI_API_URL),
        new AthleteDirectoryAdapter(),
        new ProfileStoreAdapter(),
    );
