import { PlayerResponse } from '../../domain/interfaces';
import { AthleteDirectoryPort } from '../../domain/ports';
import { PlayerService } from '../../application/services/implementation/player.service';
import { TeamService } from '../../application/services/implementation/team.service';


/** Driven adapter: AthleteDirectoryPort backed by the PostgreSQL/TypeORM services. */
export class AthleteDirectoryAdapter implements AthleteDirectoryPort {
    constructor(
        private readonly players: PlayerService = new PlayerService(),
        private readonly teams: TeamService = new TeamService(),
    ) {}

    findPlayer = (playerId: number): Promise<PlayerResponse> => this.players.findById(playerId);
    findTeamPlayers = (teamId: number): Promise<PlayerResponse[]> => this.players.findByTeamId(teamId);
    findTeamName = async (teamId: number): Promise<string> => (await this.teams.findById(teamId)).name;
}
