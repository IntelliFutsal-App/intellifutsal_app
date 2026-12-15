import { NextFunction, Response } from "express";
import jwt from "jsonwebtoken";
import { JwtPayload } from '../../domain/interfaces';
import { AuthRequest } from './auth-request.interface';
import { UnauthorizedException } from "../../domain/exceptions";
import { JWT_INVALID_OR_EXPIRED, JWT_NOT_PROVIDED } from '../../core/utilities/messages.utility';
import { JwtDataSource } from "../../core/config/jwt-source.config";


export const authMiddleware = (req: AuthRequest, res: Response, next: NextFunction) => {
    const token = req.headers.authorization?.split(" ")[1];
    if (!token) throw new UnauthorizedException(JWT_NOT_PROVIDED);
    
    try {
        const jwtPayload = jwt.verify(token, JwtDataSource.jwtAccessSecret) as JwtPayload;

        req.user = jwtPayload as JwtPayload;
        
        next();
    } catch (error) {
        throw new UnauthorizedException(JWT_INVALID_OR_EXPIRED);
    }
};