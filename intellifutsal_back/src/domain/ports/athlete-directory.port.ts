import { PlayerResponse } from '../interfaces';


/** Driven port: read access to the athletes and teams the coach works with. */
export interface AthleteDirectoryPort {
    findPlayer(playerId: number): Promise<PlayerResponse>;
    findTeamPlayers(teamId: number): Promise<PlayerResponse[]>;
    findTeamName(teamId: number): Promise<string>;
}
