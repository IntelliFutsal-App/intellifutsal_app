export class AiApiRequest {
    age!: number;
    weight!: number;
    height!: number;
    bmi!: number;
    highJump!: number;
    rightUnipodalJump!: number;
    leftUnipodalJump!: number;
    bipodalJump!: number;
    thirtyMetersTime!: number;
    thousandMetersTime!: number;
    /** Role assigned by the coaching staff; keys the position-specific prescriptions. */
    position?: string;
}   