import { apiClient } from './api';
import { isAxiosError } from 'axios';

export interface SkillSource { id: string; title: string; content: string; checksum: string; revision: number; document_id?: string; created_at: string; updated_at: string }
export interface SkillRule { id: string; instruction: string; source_id: string; quote: string }
export interface SkillScenario { id: string; name: string; input: string; expected_output: string; required_phrases: string[]; forbidden_phrases: string[] }
export interface SkillRun { id: string; skill_version: number; created_at: string; model: string; passed: number; total: number; baseline_passed: number; results: { scenario_id: string; name: string; input: string; expected_output: string; output: string; baseline_output: string; passed: boolean; baseline_passed: boolean; checks: { label: string; passed: boolean }[]; error?: string }[] }
export interface AgentSkill {
  id: string; name: string; slug: string; description: string; workflow: string; instructions: string; rules: SkillRule[]; source_ids: string[]; source_snapshots: SkillSource[]; scenarios: SkillScenario[]; gaps: string[]; version: number; status: 'draft' | 'approved'; generation_mode: 'ollama' | 'extractive'; created_at: string; updated_at: string;
  drift: { has_changes: boolean; changes: { source_id: string; title: string; old_revision: number; new_revision: number; before: string; after: string; affected_rule_ids: string[] }[] }; latest_run: SkillRun | null;
}
export interface SkillVersion { id: string; version: number; name: string; instructions: string; created_at: string; change_note: string; status: string }
export const skillsApi = {
  list: () => apiClient.get<AgentSkill[]>('/skills').then(r => r.data),
  sources: () => apiClient.get<SkillSource[]>('/skills/sources').then(r => r.data),
  createSource: (data: { title: string; content: string }) => apiClient.post<SkillSource>('/skills/sources', data).then(r => r.data),
  updateSource: (id: string, data: { title: string; content: string }) => apiClient.put<SkillSource>(`/skills/sources/${id}`, data).then(r => r.data),
  uploadSource: (file: File) => { const data = new FormData(); data.append('file', file); return apiClient.post<SkillSource>('/skills/sources/upload', data, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 180000 }).then(r => r.data); },
  importSources: (document_ids: string[]) => apiClient.post<SkillSource[]>('/skills/sources/import', { document_ids }, { timeout: 180000 }).then(r => r.data),
  create: (data: { workflow: string; source_ids: string[]; name?: string }) => apiClient.post<AgentSkill>('/skills', data, { timeout: 300000 }).then(r => r.data),
  save: (skill: AgentSkill) => apiClient.put<AgentSkill>(`/skills/${skill.id}`, { name: skill.name, description: skill.description, instructions: skill.instructions, rules: skill.rules, scenarios: skill.scenarios.map(scenario => ({ ...scenario, required_phrases: scenario.required_phrases.map(p => p.trim()).filter(Boolean), forbidden_phrases: scenario.forbidden_phrases.map(p => p.trim()).filter(Boolean) })), gaps: skill.gaps, version: skill.version }).then(r => r.data),
  refresh: (skill: AgentSkill) => apiClient.post<AgentSkill>(`/skills/${skill.id}/refresh`, { version: skill.version }, { timeout: 300000 }).then(r => r.data),
  approve: (skill: AgentSkill) => apiClient.post<AgentSkill>(`/skills/${skill.id}/approve`, { version: skill.version }).then(r => r.data),
  test: (skill: AgentSkill) => apiClient.post<SkillRun>(`/skills/${skill.id}/test`, { version: skill.version }, { timeout: 600000 }).then(r => r.data),
  versions: (id: string) => apiClient.get<SkillVersion[]>(`/skills/${id}/versions`).then(r => r.data),
  demo: () => apiClient.post<AgentSkill>('/skills/demo', {}, { timeout: 180000 }).then(r => r.data),
  download: async (skill: AgentSkill) => {
    try {
      const response = await apiClient.get(`/skills/${skill.id}/export`, { responseType: 'blob', params: { version: skill.version } });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${skill.slug}.zip`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      if (isAxiosError(error) && error.response?.data instanceof Blob) {
        let detail: unknown;
        try { detail = JSON.parse(await error.response.data.text()).detail; } catch { /* Preserve the original error when the response is not JSON. */ }
        if (typeof detail === 'string') throw new Error(detail);
        if (Array.isArray(detail)) {
          const issues = detail.map(issue => typeof issue?.msg === 'string' ? issue.msg : '').filter(Boolean);
          if (issues.length) throw new Error(issues.join('; '));
        }
      }
      throw error;
    }
  },
};
