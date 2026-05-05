export interface ReplayAgent {
  id: string;
  name: string;
  grade?: number;
  major?: string;
  x: number;
  y: number;
  action: string;
  goal?: string;
  mood: number;
  stress: number;
  support: number;
  phq9_score?: number;
  phq9_severity?: string;
  color: string;
}

export interface ReplayScene {
  id: string;
  name: string;
  category: string;
  grid_width: number;
  grid_height: number;
  palette: {
    ground: string;
    accent: string;
    decor: string;
    label: string;
  };
  zones: Array<{
    id: string;
    label: string;
    x: number;
    y: number;
  }>;
}

export interface ReplayFrame {
  step: number;
  time_label: string;
  event: string | null;
  schedule_block?: string;
  checkpoint?: {
    id: string;
    reason: string;
    selected_intervention: string;
  } | null;
  scene: ReplayScene;
  agents: ReplayAgent[];
  messages?: Array<{
    message_id: string;
    sender: string;
    topic: string;
    content: string;
    target?: string | null;
  }>;
  highlights?: Array<{
    id: string;
    source: string;
    target: string;
    mode: string;
    content: string;
    impact: {
      mood: number;
      stress: number;
      support: number;
      spread: number;
    };
  }>;
}

export interface InteractionLog {
  id: string;
  step: number;
  scene_id: string;
  source: string;
  target: string;
  event: string | null;
  mode: string;
  content: string;
  observable_behavior: string;
  provider?: string;
  model?: string;
  generation_mode?: string;
  used_fallback?: boolean;
  cache_hit?: boolean;
  elapsed_ms?: number;
  prompt_digest?: string;
  impact: {
    mood: number;
    stress: number;
    support: number;
    spread: number;
  };
}

export interface CausalChainItem {
  id: string;
  step: number;
  scene_id: string;
  cause_refs: string[];
  interaction_id: string;
  effect_ref: string;
  explanation: string;
}

export interface InterventionLog {
  id: string;
  step: number;
  scene_id: string;
  event: string;
  mode: string;
  description: string;
}

export interface BehaviorLog {
  step: number;
  scene_id: string;
  agent_id: string;
  action: string;
  goal: string;
  plan: string;
  reasoning: string;
}

export interface DialogueLog {
  step: number;
  scene_id: string;
  agent_id: string;
  interaction_id: string;
  content: string;
  mode: string;
}

export interface MentalLog {
  step: number;
  agent_id: string;
  phq9_score: number;
  phq9_severity: string;
  phq9_profile: {
    interest_loss: number;
    depressed_mood: number;
    sleep_problem: number;
    fatigue: number;
    appetite_change: number;
    low_self_worth: number;
    concentration_issue: number;
    psychomotor_change: number;
    self_harm_risk: number;
  };
  mental_state: {
    mood_valence?: number;
    stress: number;
    support: number;
    self_esteem?: number;
    energy: number;
    anxiety: number;
    loneliness: number;
    personality?: Record<string, number>;
    background_life_events?: string[];
  };
  phq9_answers?: Record<string, string>;
  assessment_checkpoint?: string;
  assessment_step?: number;
  cause_refs: string[];
}

export interface ReplayResult {
  run_id: string;
  experiment_id: string;
  generated_at: string;
  output_path?: string;
  seed?: number;
  summary: {
    steps: number;
    seed?: number;
    agentCount: number;
    behaviorCount: number;
    dialogueCount: number;
    mentalCount: number;
    interactionCount: number;
    assessmentCount?: number;
    checkpointCount?: number;
    events: string[];
    sceneSequence: string[];
  };
  behavior_logs: BehaviorLog[];
  dialogue_logs: DialogueLog[];
  mental_logs: MentalLog[];
  phq9_assessment_logs?: Array<{
    step: number;
    checkpoint: string;
    agent_id: string;
    answers: Record<string, string>;
    profile: Record<string, number>;
    score: number;
    severity: string;
  }>;
  interaction_logs: InteractionLog[];
  causal_chain: CausalChainItem[];
  intervention_logs: InterventionLog[];
  checkpoint_logs?: Array<{
    id: string;
    step: number;
    scene_id: string;
    schedule_block: string;
    reason: string;
    available_interventions: string[];
    selected_intervention: string;
  }>;
  relation_snapshot: Array<{
    source: string;
    target: string;
    weight: number;
  }>;
  replay_frames: ReplayFrame[];
}
