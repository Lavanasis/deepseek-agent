export type MediaType = "image" | "video";
export type DetectionResult = "fake" | "real";

export interface DetectionRecord {
  id: string;
  fileName: string;
  mediaType: MediaType;
  mediaUrl: string;
  thumbnailUrl?: string;
  algorithmId: string;
  algorithmName: string;
  result: DetectionResult;
  confidence: number;
  costMs: number;
  createdAt: string;
}

export interface DetectionFilters {
  keyword: string;
  mediaType: MediaType | "all";
  result: DetectionResult | "all";
  algorithmId: string;
  dateFrom: string;
  dateTo: string;
  page: number;
  pageSize: number;
}
