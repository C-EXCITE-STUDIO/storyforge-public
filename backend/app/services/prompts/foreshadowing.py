FORESHADOWING_EVALUATION_PROMPT = """你是故事剧情的监控专家。
请判断当前的局势是否满足以下任何一个未触发的伏笔条件。

## 待判定的伏笔列表
{foreshadowing_list}

## 当前局势（第 {round_num} 轮）
{situation}

请返回所有满足触发条件的伏笔ID。只输出纯 JSON。

## 输出格式
```json
{
    "triggered_ids": ["id_1", "id_2"]
}
```
如果不满足任何条件，返回空的 triggered_ids 列表。
"""
