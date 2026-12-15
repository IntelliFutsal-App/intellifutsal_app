import { CreateClusterRequest, CreatePlayerClusterRequest } from '../../domain/interfaces';
import { ProfileStorePort } from '../../domain/ports';
import { ClusterService } from '../../application/services/implementation/cluster.service';
import { PlayerClusterService } from '../../application/services/implementation/player-cluster.service';


/** Driven adapter: ProfileStorePort backed by the cluster and player_cluster tables. */
export class ProfileStoreAdapter implements ProfileStorePort {
    constructor(
        private readonly clusters: ClusterService = new ClusterService(),
        private readonly playerClusters: PlayerClusterService = new PlayerClusterService(),
    ) {}

    assignProfile = async (playerId: number, profileName: string): Promise<void> => {
        const cluster = new CreateClusterRequest();
        cluster.description = profileName;
        const saved = await this.clusters.save(cluster);

        const link = new CreatePlayerClusterRequest();
        link.playerId = playerId;
        link.clusterId = saved.id;
        await this.playerClusters.save(link);
    }
}
