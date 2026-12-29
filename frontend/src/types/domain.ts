export type ResourceStatus = 'active' | 'paused' | 'complete' | 'unknown';

export interface LabResource {
  id: string;
  name: string;
  status: ResourceStatus;
  updatedAt: string;
}

export interface ActivityPoint {
  label: string;
  findings: number;
}

export interface PageDefinition {
  title: string;
  description: string;
  eyebrow: string;
  columns: readonly string[];
}
