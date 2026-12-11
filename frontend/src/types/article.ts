export type ArticleStatus = "draft" | "published";

export interface Article {
  id: string;
  title: string;
  summary: string;
  category: string;
  tags: string[];
  coverUrl?: string;
  content: string;
  status: ArticleStatus;
  createdAt: string;
  updatedAt: string;
}
