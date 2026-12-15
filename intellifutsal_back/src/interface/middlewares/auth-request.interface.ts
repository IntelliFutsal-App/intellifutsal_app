import { Request } from "express";
import { JwtPayload } from '../../domain/interfaces';


/** HTTP request enriched by the authentication middleware (interface layer only). */
export interface AuthRequest extends Request {
    user?: JwtPayload;
}
