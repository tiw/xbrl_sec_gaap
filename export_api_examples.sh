#!/bin/bash

# ============================================================================
# 数据导出和集成功能 API 使用示例
# Export and Integration Functionality API Usage Examples
# ============================================================================

BASE_URL="http://localhost:8000/api/v1"

echo "🚀 分类标准知识库导出 API 使用示例"
echo "============================================"

# ============================================================================
# 示例 1: 基本导出 - Basic Export
# ============================================================================

echo ""
echo "=== 示例 1: 基本导出 ==="

# 创建JSON格式导出任务
echo "📋 创建导出任务..."
TASK_RESPONSE=$(curl -s -X POST "$BASE_URL/export/" \
  -H "Content-Type: application/json" \
  -d '{
    "format": "json",
    "include_concepts": true,
    "include_relationships": true,
    "include_calculations": true,
    "taxonomy_sources": ["GAAP"],
    "compress": true,
    "include_metadata": true
  }')

TASK_ID=$(echo $TASK_RESPONSE | jq -r '.task_id')
echo "✅ 任务创建成功: $TASK_ID"

# 监控任务状态
echo "🔄 监控任务进度..."
while true; do
  STATUS_RESPONSE=$(curl -s "$BASE_URL/export/tasks/$TASK_ID")
  STATUS=$(echo $STATUS_RESPONSE | jq -r '.status')
  PROGRESS=$(echo $STATUS_RESPONSE | jq -r '.progress')
  
  echo "状态: $STATUS, 进度: $PROGRESS%"
  
  if [ "$STATUS" = "completed" ]; then
    echo "✅ 导出完成!"
    FILE_PATH=$(echo $STATUS_RESPONSE | jq -r '.file_path')
    FILE_SIZE=$(echo $STATUS_RESPONSE | jq -r '.file_size')
    echo "📁 文件: $FILE_PATH"
    echo "📊 大小: $FILE_SIZE bytes"
    break
  elif [ "$STATUS" = "failed" ]; then
    ERROR_MSG=$(echo $STATUS_RESPONSE | jq -r '.error_message')
    echo "❌ 导出失败: $ERROR_MSG"
    break
  fi
  
  sleep 2
done

# 下载导出文件
if [ "$STATUS" = "completed" ]; then
  echo "📥 下载导出文件..."
  curl -s "$BASE_URL/export/tasks/$TASK_ID/download" -o "export_$TASK_ID.zip"
  echo "✅ 文件已下载: export_$TASK_ID.zip"
fi

# ============================================================================
# 示例 2: 批量导出 - Bulk Export
# ============================================================================

echo ""
echo "=== 示例 2: 批量导出 ==="

# 创建批量导出任务
echo "📋 创建批量导出任务..."
BULK_RESPONSE=$(curl -s -X POST "$BASE_URL/export/bulk" \
  -H "Content-Type: application/json" \
  -d '{
    "exports": [
      {
        "format": "json",
        "include_concepts": true,
        "include_relationships": false,
        "taxonomy_sources": ["GAAP"],
        "compress": true
      },
      {
        "format": "csv",
        "include_concepts": true,
        "include_relationships": true,
        "taxonomy_sources": ["SRT"],
        "compress": false
      }
    ],
    "parallel_execution": true,
    "max_concurrent_tasks": 2
  }')

TASK_IDS=($(echo $BULK_RESPONSE | jq -r '.task_ids[]'))
TOTAL_TASKS=$(echo $BULK_RESPONSE | jq -r '.total_tasks')

echo "✅ 创建了 $TOTAL_TASKS 个批量任务"
for i in "${!TASK_IDS[@]}"; do
  echo "任务 $((i+1)): ${TASK_IDS[$i]}"
done

# 监控所有批量任务
echo "🔄 监控批量任务进度..."
while true; do
  ALL_DONE=true
  
  for i in "${!TASK_IDS[@]}"; do
    TASK_ID=${TASK_IDS[$i]}
    STATUS_RESPONSE=$(curl -s "$BASE_URL/export/tasks/$TASK_ID")
    STATUS=$(echo $STATUS_RESPONSE | jq -r '.status')
    PROGRESS=$(echo $STATUS_RESPONSE | jq -r '.progress')
    
    echo "任务 $((i+1)): $STATUS ($PROGRESS%)"
    
    if [ "$STATUS" != "completed" ] && [ "$STATUS" != "failed" ]; then
      ALL_DONE=false
    fi
  done
  
  if [ "$ALL_DONE" = true ]; then
    break
  fi
  
  echo "---"
  sleep 3
done

echo "✅ 所有批量任务完成"

# ============================================================================
# 示例 3: 高级过滤导出 - Advanced Filtering
# ============================================================================

echo ""
echo "=== 示例 3: 高级过滤导出 ==="

# 导出特定类型的概念
echo "📋 创建过滤导出任务..."
FILTER_RESPONSE=$(curl -s -X POST "$BASE_URL/export/" \
  -H "Content-Type: application/json" \
  -d '{
    "format": "json",
    "include_concepts": true,
    "include_relationships": false,
    "include_calculations": false,
    "taxonomy_sources": ["GAAP"],
    "concept_filters": {
      "data_type": "monetary",
      "abstract": false,
      "period_type": "instant"
    },
    "compress": true
  }')

FILTER_TASK_ID=$(echo $FILTER_RESPONSE | jq -r '.task_id')
echo "✅ 过滤导出任务创建: $FILTER_TASK_ID"

# 等待完成
echo "⏳ 等待过滤导出完成..."
while true; do
  STATUS_RESPONSE=$(curl -s "$BASE_URL/export/tasks/$FILTER_TASK_ID")
  STATUS=$(echo $STATUS_RESPONSE | jq -r '.status')
  
  if [ "$STATUS" = "completed" ] || [ "$STATUS" = "failed" ]; then
    echo "📊 过滤导出状态: $STATUS"
    break
  fi
  
  sleep 1
done

# ============================================================================
# 示例 4: 任务管理 - Task Management
# ============================================================================

echo ""
echo "=== 示例 4: 任务管理 ==="

# 列出所有任务
echo "📋 列出所有导出任务..."
TASKS_RESPONSE=$(curl -s "$BASE_URL/export/tasks?limit=10")
echo $TASKS_RESPONSE | jq -r '.[] | "任务: \(.task_id[0:8]) | 状态: \(.status) | 进度: \(.progress)%"'

# 获取系统统计
echo ""
echo "📊 获取导出系统统计..."
STATS_RESPONSE=$(curl -s "$BASE_URL/export/statistics")
echo "总任务数: $(echo $STATS_RESPONSE | jq -r '.total_tasks')"
echo "完成任务: $(echo $STATS_RESPONSE | jq -r '.completed_tasks')"
echo "失败任务: $(echo $STATS_RESPONSE | jq -r '.failed_tasks')"
echo "成功率: $(echo $STATS_RESPONSE | jq -r '.success_rate')%"
echo "总导出大小: $(echo $STATS_RESPONSE | jq -r '.total_exported_size_bytes') bytes"

# ============================================================================
# 示例 5: 文件完整性验证 - File Integrity Validation
# ============================================================================

echo ""
echo "=== 示例 5: 文件完整性验证 ==="

if [ ! -z "$TASK_ID" ]; then
  echo "🔒 验证文件完整性..."
  VALIDATION_RESPONSE=$(curl -s "$BASE_URL/export/tasks/$TASK_ID/validate")
  IS_VALID=$(echo $VALIDATION_RESPONSE | jq -r '.valid')
  
  if [ "$IS_VALID" = "true" ]; then
    echo "✅ 文件完整性验证通过"
    CHECKSUM=$(echo $VALIDATION_RESPONSE | jq -r '.current_checksum')
    echo "🔒 校验和: ${CHECKSUM:0:16}..."
  else
    echo "❌ 文件完整性验证失败"
  fi
fi

# ============================================================================
# 示例 6: 数据格式转换 - Data Format Transformation
# ============================================================================

echo ""
echo "=== 示例 6: 数据格式转换 ==="

# 转换JSON到CSV格式
echo "🔄 执行格式转换..."
TRANSFORM_RESPONSE=$(curl -s -X POST "$BASE_URL/export/transform" \
  -H "Content-Type: application/json" \
  -d '{
    "source_format": "json",
    "target_format": "csv",
    "source_file_path": "/exports/taxonomy_export_20250101_120000.json",
    "transformation_options": {
      "flatten_hierarchies": true,
      "include_all_labels": false
    }
  }')

SUCCESS=$(echo $TRANSFORM_RESPONSE | jq -r '.success')
if [ "$SUCCESS" = "true" ]; then
  SOURCE_FILE=$(echo $TRANSFORM_RESPONSE | jq -r '.source_file')
  TARGET_FILE=$(echo $TRANSFORM_RESPONSE | jq -r '.target_file')
  echo "✅ 格式转换成功: $SOURCE_FILE -> $TARGET_FILE"
else
  ERROR_MSG=$(echo $TRANSFORM_RESPONSE | jq -r '.error_message')
  echo "❌ 格式转换失败: $ERROR_MSG"
fi

# ============================================================================
# 示例 7: 清理旧文件 - Cleanup Old Files
# ============================================================================

echo ""
echo "=== 示例 7: 清理旧文件 ==="

# 清理7天前的文件
echo "🧹 清理旧的导出文件..."
CLEANUP_RESPONSE=$(curl -s -X DELETE "$BASE_URL/export/cleanup?max_age_days=7")
MESSAGE=$(echo $CLEANUP_RESPONSE | jq -r '.message')
echo "$MESSAGE"

# ============================================================================
# 示例 8: 获取支持的格式 - Get Supported Formats
# ============================================================================

echo ""
echo "=== 示例 8: 获取支持的格式 ==="

echo "📋 支持的导出格式:"
FORMATS_RESPONSE=$(curl -s "$BASE_URL/export/formats")
echo $FORMATS_RESPONSE | jq -r '.[]' | while read format; do
  echo "  - $format"
done

echo ""
echo "🎉 所有API示例演示完成!"

# ============================================================================
# 辅助函数 - Helper Functions
# ============================================================================

# 函数：等待任务完成
wait_for_task() {
  local task_id=$1
  local timeout=${2:-60}
  local waited=0
  
  while [ $waited -lt $timeout ]; do
    STATUS_RESPONSE=$(curl -s "$BASE_URL/export/tasks/$task_id")
    STATUS=$(echo $STATUS_RESPONSE | jq -r '.status')
    
    if [ "$STATUS" = "completed" ] || [ "$STATUS" = "failed" ]; then
      echo $STATUS
      return 0
    fi
    
    sleep 1
    waited=$((waited + 1))
  done
  
  echo "timeout"
  return 1
}

# 函数：格式化文件大小
format_size() {
  local size=$1
  if [ $size -gt 1048576 ]; then
    echo "$(($size / 1048576)) MB"
  elif [ $size -gt 1024 ]; then
    echo "$(($size / 1024)) KB"
  else
    echo "$size bytes"
  fi
}