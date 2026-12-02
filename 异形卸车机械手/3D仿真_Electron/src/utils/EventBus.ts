// =====================================================
// 类型安全的事件总线
// 用于 UI 组件间解耦通信
// =====================================================

type EventHandler<T> = (payload: T) => void;

interface EventEntry<T> {
  handler: EventHandler<T>;
  once: boolean;
}

class TypedEventEmitter<T> {
  private listeners: EventEntry<T>[] = [];

  on(handler: EventHandler<T>): void {
    this.listeners.push({ handler, once: false });
  }

  once(handler: EventHandler<T>): void {
    this.listeners.push({ handler, once: true });
  }

  off(handler: EventHandler<T>): void {
    const idx = this.listeners.findIndex((e) => e.handler === handler);
    if (idx >= 0) this.listeners.splice(idx, 1);
  }

  emit(payload: T): void {
    for (let i = this.listeners.length - 1; i >= 0; i--) {
      const entry = this.listeners[i];
      entry.handler(payload);
      if (entry.once) this.listeners.splice(i, 1);
    }
  }

  clear(): void {
    this.listeners.length = 0;
  }
}

// ---- 事件类型定义 ----

export interface JointUpdateEvent {
  theta1: number;
  theta2: number;
  theta3: number;
  agvX: number;
}

export interface TargetUpdateEvent {
  x: number;
  z: number;
  phi: number;
}

export interface CollisionEvent {
  active: boolean;
  code: number;
  reasons: string[];
}

export interface ModeChangeEvent {
  mode: 'ik' | 'fk' | 'teach' | 'sequence';
}

export interface WaypointSequenceEvent {
  action: 'start' | 'pause' | 'stop' | 'complete';
  currentIndex?: number;
  totalCount?: number;
}

// ---- 事件总线单例 ----

export class EventBus {
  readonly joints = new TypedEventEmitter<JointUpdateEvent>();
  readonly target = new TypedEventEmitter<TargetUpdateEvent>();
  readonly collision = new TypedEventEmitter<CollisionEvent>();
  readonly mode = new TypedEventEmitter<ModeChangeEvent>();
  readonly waypointSeq = new TypedEventEmitter<WaypointSequenceEvent>();
  readonly appReady = new TypedEventEmitter<void>();
  readonly paramsChanged = new TypedEventEmitter<void>();

  /** 清除所有监听器 */
  clearAll(): void {
    this.joints.clear();
    this.target.clear();
    this.collision.clear();
    this.mode.clear();
    this.waypointSeq.clear();
    this.appReady.clear();
    this.paramsChanged.clear();
  }
}

/** 全局事件总线单例 */
export const eventBus = new EventBus();