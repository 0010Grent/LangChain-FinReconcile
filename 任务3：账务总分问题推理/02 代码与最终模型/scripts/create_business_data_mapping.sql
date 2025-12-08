-- ========================================
-- 业务规则与四表数据验证映射系统
-- 目标: 将43条纯业务规则与四表数据建立可验证的映射关系
-- 设计理念: 总分不平=问题，自动垫平=修复手段，需要找出真实错误原因
-- 创建时间: 2025-11-09
-- ========================================

-- ========================================
-- 核心映射表：业务规则 → 数据验证SQL
-- ========================================
CREATE TABLE IF NOT EXISTS business_rule_data_mapping (
    mapping_id VARCHAR PRIMARY KEY,
    business_rule_id VARCHAR,           -- 对应business_rules表的rule_id
    verification_name VARCHAR,          -- 验证项名称
    verification_sql TEXT,              -- 具体的验证SQL (使用四表数据)
    expected_result_type VARCHAR,       -- 期望结果类型: COUNT/BOOLEAN/VALUE
    violation_threshold VARCHAR,        -- 违规阈值 (如 "> 0", "= FALSE", "!= 0")
    violation_meaning TEXT,             -- 如果违规，说明什么问题
    related_tables VARCHAR,             -- 涉及的数据表
    priority INTEGER,                   -- 验证优先级
    created_date DATE,
    FOREIGN KEY (business_rule_id) REFERENCES business_rules(rule_id)
);

-- ========================================
-- 核心映射：BR001 交易核算分离原则
-- ========================================

-- 验证1: 垫平传票的存在性和规范性
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_BR001_001',
    'BR001',
    '垫平传票存在性验证',
    'SELECT COUNT(*) FROM bptvchh_table WHERE 科目号 IN (SELECT 科目号 FROM aitrp06_table WHERE ABS(总分差额) > 0.01) AND 传票摘要 LIKE ''%垫平%'' OR 传票摘要 LIKE ''%核算异常%''',
    'COUNT',
    '= 0',
    '存在总分不平但缺少对应的垫平传票，违反交易核算分离原则',
    'bptvchh_table,aitrp06_table',
    1,
    CURRENT_DATE
);

-- 验证2: 垫平后是否有人工跟进记录
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_BR001_002',
    'BR001',
    '垫平后续处理验证',
    'SELECT COUNT(*) FROM bptvchh_table WHERE (传票摘要 LIKE ''%垫平%'' OR 传票摘要 LIKE ''%核算异常%'') AND 传票状态 = ''未处理''',
    'COUNT',
    '> 0',
    '存在未处理的垫平传票，违反事后人工跟进的要求',
    'bptvchh_table',
    2,
    CURRENT_DATE
);

-- ========================================
-- 核心映射：BR005 借贷记账法
-- ========================================

-- 验证1: 传票借贷平衡检查
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_BR005_001',
    'BR005',
    '传票借贷平衡验证',
    'SELECT COUNT(*) FROM (SELECT 传票号, SUM(CASE WHEN 借贷标志=''借'' THEN 金额 ELSE 0 END) as 借方合计, SUM(CASE WHEN 借贷标志=''贷'' THEN 金额 ELSE 0 END) as 贷方合计 FROM bptvchh_table GROUP BY 传票号 HAVING ABS(借方合计 - 贷方合计) > 0.01) t',
    'COUNT',
    '> 0',
    '存在借贷不平的传票，违反借贷记账法基本原则',
    'bptvchh_table',
    1,
    CURRENT_DATE
);

-- 验证2: 按机构货币的借贷平衡
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_BR005_002',
    'BR005',
    '机构币种借贷平衡验证',
    'SELECT COUNT(*) FROM (SELECT 机构号, 币种, 会计日期, SUM(CASE WHEN 借贷标志=''借'' THEN 金额 ELSE 0 END) as 借方, SUM(CASE WHEN 借贷标志=''贷'' THEN 金额 ELSE 0 END) as 贷方 FROM bptvchh_table GROUP BY 机构号, 币种, 会计日期 HAVING ABS(借方-贷方) > 0.01) t',
    'COUNT',
    '> 0',
    '存在按机构、币种不平衡的记账，违反借贷记账法要求',
    'bptvchh_table',
    2,
    CURRENT_DATE
);

-- ========================================
-- 核心映射：异常处理规则验证
-- ========================================

-- 验证1: 科目属性异常的垫平处理
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_EXC_001',
    '',  -- 关联到exception_handling_rules
    '科目属性异常垫平验证',
    'SELECT COUNT(*) FROM aitrp06_table a LEFT JOIN bptvchh_table b ON a.科目号 = b.科目号 AND b.传票摘要 LIKE ''%科目异常%'' WHERE ABS(a.总分差额) > 0.01 AND b.传票号 IS NULL',
    'COUNT',
    '> 0',
    '科目存在总分不平但未找到科目异常垫平传票',
    'aitrp06_table,bptvchh_table',
    1,
    CURRENT_DATE
);

-- 验证2: 内部户异常的处理验证
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_EXC_002',
    '',
    '内部户异常处理验证',
    'SELECT COUNT(*) FROM aitbb02_table a INNER JOIN aitrp06_table b ON a.科目号 = b.科目号 WHERE ABS(b.总分差额) > 0.01 AND a.内部户状态 IN (''销户'', ''停用'')',
    'COUNT',
    '> 0',
    '存在状态异常内部户导致的总分不平，可能未正确处理',
    'aitbb02_table,aitrp06_table',
    1,
    CURRENT_DATE
);

-- ========================================
-- 核心映射：垫平机制规则验证 (PAD001-006)
-- ========================================

-- 验证1: PAD001 - 只在原交易机构垫平
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_PAD001',
    'PAD001',
    '原机构垫平规则验证',
    'SELECT COUNT(*) FROM bptvchh_table v1 INNER JOIN bptvchh_table v2 ON v1.关联传票号 = v2.传票号 WHERE v1.传票摘要 LIKE ''%垫平%'' AND v1.机构号 != v2.机构号',
    'COUNT',
    '> 0',
    '存在跨机构垫平操作，违反PAD001规则',
    'bptvchh_table',
    1,
    CURRENT_DATE
);

-- 验证2: PAD002 - 按机构币种垫平
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_PAD002',
    'PAD002',
    '机构币种垫平验证',
    'SELECT COUNT(*) FROM bptvchh_table WHERE 传票摘要 LIKE ''%垫平%'' AND (机构号 IS NULL OR 币种 IS NULL)',
    'COUNT',
    '> 0',
    '垫平传票缺少机构或币种信息，违反PAD002规则',
    'bptvchh_table',
    2,
    CURRENT_DATE
);

-- ========================================
-- 核心映射：总分核对规则验证 (BR003-BR004)
-- ========================================

-- 验证1: BR003 内部户与总账余额核对
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_BR003',
    'BR003',
    '内部户总账核对验证',
    'SELECT COUNT(*) FROM (SELECT a.机构号, a.科目号, a.币种, SUM(a.余额) as 内部户余额, b.总账余额 FROM aitbb02_table a INNER JOIN aitrp06_table b ON a.机构号=b.机构号 AND a.科目号=b.科目号 AND a.币种=b.币种 GROUP BY a.机构号, a.科目号, a.币种, b.总账余额 HAVING ABS(SUM(a.余额) - b.总账余额) > 0.01) t',
    'COUNT',
    '> 0',
    '内部户汇总余额与总账余额不符，违反BR003规则',
    'aitbb02_table,aitrp06_table',
    1,
    CURRENT_DATE
);

-- 验证2: BR004 分户账转换总账后核对
INSERT INTO business_rule_data_mapping VALUES (
    'MAP_BR004',
    'BR004',
    '分户账转换核对验证',
    'SELECT COUNT(*) FROM aitrp06_table WHERE ABS(分户账余额 - 总账余额) > 0.01',
    'COUNT',
    '> 0',
    '分户账余额与总账余额不一致，违反BR004规则',
    'aitrp06_table',
    1,
    CURRENT_DATE
);

-- ========================================
-- 综合推理模式表 (基于多规则组合)
-- ========================================
CREATE TABLE IF NOT EXISTS comprehensive_reasoning_patterns (
    pattern_id VARCHAR PRIMARY KEY,
    pattern_name VARCHAR,
    rule_violation_combination TEXT,    -- 违反的规则组合
    data_evidence_pattern TEXT,         -- 数据证据模式
    root_cause_analysis TEXT,          -- 根本原因分析
    business_impact TEXT,               -- 业务影响
    remediation_steps TEXT[],           -- 修复步骤
    prevention_measures TEXT[],         -- 预防措施
    confidence_score FLOAT              -- 置信度
);

-- 推理模式1: 垫平机制失效
INSERT INTO comprehensive_reasoning_patterns VALUES (
    'PATTERN_001',
    '垫平机制失效模式',
    'BR001违反 + PAD001违反 + 缺少垫平传票',
    '总分不平 + 无对应垫平记录 + 可能跨机构操作',
    '交易核算分离机制未正确执行，系统未能自动垫平或垫平操作不规范，导致异常累积形成总分不平',
    '账务数据不准确，影响财务报表真实性，违反监管要求',
    ['检查自动垫平程序配置', '核实异常交易的处理流程', '重新执行规范的垫平操作', '核销相关差额'],
    ['完善垫平机制监控', '建立异常预警机制', '加强操作规范培训'],
    0.90
);

-- 推理模式2: 借贷记账法违反
INSERT INTO comprehensive_reasoning_patterns VALUES (
    'PATTERN_002',
    '借贷记账法违反模式',
    'BR005违反 + 传票借贷不平',
    '传票明细借贷不等 + 可能存在录入错误',
    '基础记账规则违反，可能由人工录入错误、系统计算异常或业务逻辑错误导致',
    '违反会计基础准则，数据完整性受损，审计风险增加',
    ['逐笔检查不平传票', '核实业务逻辑正确性', '修正错误分录', '重新平衡账务'],
    ['加强录入验证机制', '完善系统自动检查', '建立复核流程'],
    0.95
);

-- 推理模式3: 数据同步异常
INSERT INTO comprehensive_reasoning_patterns VALUES (
    'PATTERN_003',
    '数据同步异常模式',
    'BR003/BR004违反 + 数据一致性问题',
    '分户与总账不一致 + 可能存在时点差异',
    '数据处理时点不一致或同步机制故障，导致各层级数据无法及时同步',
    '数据时效性问题，决策依据不准确，操作风险增加',
    ['检查数据同步时点', '核实同步程序运行状态', '重新执行数据同步', '核对一致性'],
    ['优化同步机制', '建立实时监控', '设置同步失败告警'],
    0.85
);

-- ========================================
-- 智能推理引擎视图
-- ========================================
CREATE OR REPLACE VIEW v_comprehensive_reasoning_engine AS
WITH rule_violations AS (
    -- 动态执行所有业务规则验证
    -- 注意: 在实际使用时需要动态替换参数
    SELECT
        mapping_id,
        business_rule_id,
        verification_name,
        -- 这里需要动态执行verification_sql并获取结果
        0 as violation_detected  -- 占位符，实际需要动态计算
    FROM business_rule_data_mapping
),
violation_summary AS (
    SELECT
        COUNT(*) as total_violations,
        STRING_AGG(business_rule_id, ',') as violated_rules,
        STRING_AGG(verification_name, '; ') as evidence_pattern
    FROM rule_violations
    WHERE violation_detected = 1
)
SELECT
    v.violated_rules,
    v.evidence_pattern,
    p.pattern_name,
    p.root_cause_analysis,
    p.business_impact,
    p.remediation_steps,
    p.confidence_score
FROM violation_summary v
LEFT JOIN comprehensive_reasoning_patterns p
ON v.violated_rules LIKE '%' || SPLIT_PART(p.rule_violation_combination, '+', 1) || '%';

-- ========================================
-- 使用示例和测试
-- ========================================

SELECT '✅ 业务规则与数据验证映射系统创建完成' as 状态;

SELECT
    '映射关系统计' as 类型,
    COUNT(*) as 映射数量,
    COUNT(DISTINCT business_rule_id) as 覆盖规则数
FROM business_rule_data_mapping

UNION ALL

SELECT
    '推理模式统计',
    COUNT(*),
    NULL
FROM comprehensive_reasoning_patterns;

-- 显示核心映射关系
SELECT
    '核心业务规则映射关系' as 说明;

SELECT
    m.business_rule_id as 业务规则,
    b.rule_title as 规则名称,
    m.verification_name as 验证项目,
    m.related_tables as 涉及表,
    m.priority as 优先级
FROM business_rule_data_mapping m
LEFT JOIN business_rules b ON m.business_rule_id = b.rule_id
ORDER BY m.priority, m.business_rule_id;

-- ========================================
-- 动态验证接口（供agent_core.py调用）
-- ========================================

-- 函数: 执行特定科目的业务规则验证
-- 注意: 实际实现时需要在Python中动态替换参数
/*
示例调用逻辑:
1. 获取科目号 subject_code = '01018114'
2. 动态替换所有verification_sql中的参数
3. 执行验证SQL获取结果
4. 根据violation_threshold判断是否违规
5. 匹配comprehensive_reasoning_patterns找到对应模式
6. 生成智能推理分析报告
*/