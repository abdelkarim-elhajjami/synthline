export type OperationType = "generation" | "optimization";

export interface OperationError {
    operation: OperationType;
    message: string;
}
