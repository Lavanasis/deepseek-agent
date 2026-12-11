import type { MediaType } from "./detection";

export interface Algorithm {
  id: string;
  name: string;
  mediaType: MediaType;
  version: string;
  enabled: boolean;
  threshold: number;
  description: string;
  updatedAt: string;
}
