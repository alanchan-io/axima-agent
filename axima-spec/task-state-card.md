# 任务状态卡 v1.0 / Task State Card v1.0

用于 Plan-Act 的 DAG 任务步骤持久化。

## 格式 / Format

```json
{
  "id": "step-1",
  "description": "修改配置文件",
  "depends_on": ["step-0"],
  "readonly": false,
  "status": "pending|done|failed",
  "action": "可选的动作标识"
}
```

## 状态机 / State machine

```
pending → done
pending → failed
```

执行顺序按拓扑排序（DAG），循环依赖视为错误。
