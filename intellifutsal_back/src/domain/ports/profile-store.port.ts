/** Driven port: records the profile the analytical core returned for an athlete. */
export interface ProfileStorePort {
    assignProfile(playerId: number, profileName: string): Promise<void>;
}
