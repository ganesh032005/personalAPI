export interface Profile {
  about: { name: string; tagline?: string; location?: string; education?: string; [k: string]: string | undefined };
  skills: Record<string, string[]>;
  links: Record<string, string>;
  interests: string[];
  fun_facts: string[];
}

export interface Project {
  id: number;
  slug: string;
  name: string;
  summary: string;
  body: string;
  tags: string[];
  repo_url: string | null;
  live_url: string | null;
  featured: boolean;
  sort_order: number;
  created_at: string;
  updated_at: string;
}

export type ProjectInput = Omit<Project, "id" | "created_at" | "updated_at" | "slug"> & { slug?: string };

export interface PostSummary {
  id: number;
  slug: string;
  title: string;
  summary: string;
  tags: string[];
  published: boolean;
  published_at: string | null;
  created_at: string;
  updated_at: string;
  reading_minutes: number;
}

export interface Post extends PostSummary {
  body: string;
}

export interface PostInput {
  title: string;
  slug?: string;
  summary: string;
  body: string;
  tags: string[];
  published: boolean;
}

export interface Repo {
  name: string;
  description: string | null;
  language: string | null;
  stars: number;
  forks: number;
  pushed_at: string;
  url: string;
  is_fork: boolean;
}

export interface GitHubSummary {
  username: string;
  name: string | null;
  bio: string | null;
  avatar_url: string | null;
  public_repos: number;
  followers: number;
  following: number;
  url: string;
  total_stars: number;
  languages: Record<string, number>;
  recent_repos: Repo[];
}

export interface GitHubActivity {
  days: string[];
  commits: number[];
}

export interface StatsSummary {
  today: { screen_time_min: number | null; workout_min: number | null };
  screen_time_7d_avg_min: number | null;
  workout_days_30d: number;
  workout_minutes_30d: number;
  workout_streak: number;
}

export interface MetricSeries {
  metric: string;
  days: string[];
  series: Record<string, (number | null)[]>;
}

export interface MetricInfo {
  metric: string;
  entries: number;
  first_day: string;
  last_day: string;
}

export interface Entry {
  day: string;
  metric: string;
  device: string;
  value: number;
  note: string;
}

export interface Message {
  id: number;
  name: string;
  email: string;
  subject: string;
  body: string;
  read: boolean;
  created_at: string;
}

export interface Overview {
  projects: number;
  posts: number;
  drafts: number;
  messages: number;
  unread_messages: number;
  metric_entries: number;
  views_30d: number;
}

export interface Analytics {
  days: string[];
  views: number[];
  total: number;
  top_paths: { path: string; views: number }[];
}

export interface Health {
  status: string;
  version: string;
  database: string;
  assistant: "llm" | "retrieval";
  admin_enabled: boolean;
}

export interface ChatSource {
  title: string;
  kind: string;
  url: string | null;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}
