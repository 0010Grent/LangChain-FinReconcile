# ========================================
# 数据驱动的业务推理规则系统 (基于四表分析)
# 目标: 通过验证四表数据完整性推理总分不平的真实原因
# 设计理念: 数据说话，不依赖业务规则文档
# 创建时间: 2025-11-09
# ========================================

-- 四表数据完整性验证规则表
CREATE TABLE IF NOT EXISTS data_integrity_rules (
    rule_id VARCHAR PRIMARY KEY,
    rule_name VARCHAR,
    description TEXT,
    check_sql TEXT,                    -- 检查SQL语句
    expected_result VARCHAR,           -- 期望结果类型
    implication_if_true TEXT,          -- 如果条件为真的含义
    implication_if_false TEXT,         -- 如果条件为假的含义
    priority INTEGER,                  -- 优先级 (1最高)
    reasoning_template TEXT            -- 推理模板
);

-- ========================================
-- 核心推理规则 (基于四表完整分析发现)
-- ========================================

-- 规则1: 传票完整性检查 (最关键的发现)
INSERT INTO data_integrity_rules VALUES (
    'DI001',
    '传票完整性验证',
    '检查总分不平科目是否存在对应的传票记录',
    'SELECT COUNT(*) FROM bptvchh_table WHERE 科目号 = ''{subject_code}''',
    'COUNT',
    '该科目的总分不平是由正常交易流程产生的异常，需要查找传票中的具体错误原因',
    '该科目缺少传票流程支撑，总分不平可能源自系统直接调整、期初余额或数据迁移',
    1,
    '经过传票完整性验证，科目{subject_code}在传票表中{has_vouchers}。{conclusion}'
);

-- 规则2: 交易历史验证
INSERT INTO data_integrity_rules VALUES (
    'DI002',
    '交易历史验证',
    '检查总分不平科目的账号是否有交易历史记录',
    'SELECT COUNT(*) FROM bptfhist_table f INNER JOIN aitbb02_table a ON f.记账账号 = a.账号 WHERE a.科目号 = ''{subject_code}''',
    'COUNT',
    '该科目有完整的交易历史，总分不平源自交易过程中的问题',
    '该科目缺少交易历史，表明余额可能是批量导入或系统调整产生',
    2,
    '交易历史验证显示科目{subject_code}{has_transaction_history}。{conclusion}'
);

-- 规则3: 分户总账一致性检查
INSERT INTO data_integrity_rules VALUES (
    'DI003',
    '分户总账数据一致性',
    '检查aitbb02表和aitrp06表的总账余额是否一致',
    'WITH aitbb02_total AS (SELECT SUM(总账余额) as total FROM aitbb02_table WHERE 科目号=''{subject_code}'' AND 机构号=''{org_id}'' AND 币种=''{currency_code}''), aitrp06_data AS (SELECT 总账余额 FROM aitrp06_table WHERE 科目号=''{subject_code}'' AND 机构号=''{org_id}'' AND 币种=''{currency}'') SELECT CASE WHEN ABS(COALESCE(a.total,0) - COALESCE(b.总账余额,0)) < 0.01 THEN 1 ELSE 0 END FROM aitbb02_total a CROSS JOIN aitrp06_data b',
    'BOOLEAN',
    '两个表的总账余额一致，说明数据同步正常，差额问题在于分户账汇总计算',
    '两个表的总账余额不一致，说明存在数据同步问题或处理时点差异',
    3,
    '数据一致性检查发现{consistency_status}。{conclusion}'
);

-- 规则4: 币种映射验证
INSERT INTO data_integrity_rules VALUES (
    'DI004',
    '币种编码映射验证',
    '验证不同表之间币种编码的映射关系',
    'SELECT COUNT(*) FROM currency_mapping WHERE aitrp06_code = ''{currency}''',
    'COUNT',
    '币种编码映射正常，数据关联无问题',
    '币种编码可能存在映射问题，影响数据关联查询',
    4,
    '币种编码验证: {currency}在映射表中{mapping_status}。{conclusion}'
);

-- 规则5: 数据时间一致性验证
INSERT INTO data_integrity_rules VALUES (
    'DI005',
    '数据时间点一致性',
    '检查各表数据是否来自同一会计日期',
    'SELECT COUNT(DISTINCT 会计日期) as date_count FROM (SELECT 会计日期 FROM aitbb02_table UNION ALL SELECT 会计日期 FROM bptvchh_table UNION ALL SELECT 会计日期 FROM bptfhist_table)',
    'COUNT',
    '各表数据来自同一时点，时间一致性良好',
    '各表数据可能来自不同时点，存在时间差异问题',
    5,
    '时间一致性检查显示{time_consistency}。{conclusion}'
);

-- ========================================
-- 推理结果映射表
-- ========================================
CREATE TABLE IF NOT EXISTS reasoning_conclusions (
    pattern_key VARCHAR PRIMARY KEY,       -- 规则组合结果的模式键
    root_cause_category VARCHAR,           -- 根本原因分类
    detailed_analysis TEXT,                -- 详细分析
    fix_suggestions TEXT[],                -- 修复建议
    confidence_score FLOAT                 -- 置信度
);

-- 推理结果模式 (基于规则验证结果组合)
INSERT INTO reasoning_conclusions VALUES (
    'no_voucher_no_history',
    '系统调整类不平',
    '该科目的总分不平不是由正常业务交易引起的。缺少传票记录和交易历史表明这些余额可能来自：(1)系统直接调整 (2)历史数据迁移 (3)期初余额设置 (4)批量数据导入。这类不平的根本原因是缺少完整的交易流程支撑。',
    ['检查系统操作日志确认是否有批量调整', '核实是否为历史数据迁移遗留', '联系系统管理员确认期初余额设置', '建立完整的调整传票流程'],
    0.95
);

INSERT INTO reasoning_conclusions VALUES (
    'has_voucher_has_history',
    '交易流程类不平',
    '该科目存在完整的传票记录和交易历史，说明总分不平是由正常业务交易过程中的问题引起的。需要深入分析传票明细找出具体的记账错误、科目使用错误或金额计算错误。',
    ['逐笔核查传票明细的借贷方向', '验证科目使用是否正确', '检查金额计算是否准确', '确认传票审批流程是否完整'],
    0.90
);

INSERT INTO reasoning_conclusions VALUES (
    'no_voucher_has_history',
    '数据同步类不平',
    '存在交易历史但缺少传票记录，表明交易数据与传票数据之间存在同步问题。可能是传票生成失败、传票表数据丢失或系统接口问题。',
    ['检查传票生成程序是否正常', '核实传票表数据完整性', '验证系统接口状态', '重新生成缺失传票'],
    0.85
);

INSERT INTO reasoning_conclusions VALUES (
    'data_inconsistency',
    '数据一致性问题',
    'aitbb02表和aitrp06表的总账余额不一致，说明数据处理过程中存在同步问题或计算错误。这通常是由系统处理时点差异、数据更新不同步或汇总计算错误导致的。',
    ['检查数据更新时间点', '验证汇总计算逻辑', '核实数据同步机制', '重新计算并更新汇总数据'],
    0.88
);

-- ========================================
-- 查询视图：智能推理引擎
-- ========================================
CREATE OR REPLACE VIEW v_intelligent_reasoning AS
WITH rule_results AS (
    -- 这里需要在运行时动态替换参数
    SELECT 'DI001' as rule_id, 0 as result_value, '无传票记录' as result_description
    UNION ALL
    SELECT 'DI002', 0, '无交易历史'
    UNION ALL
    SELECT 'DI003', 0, '数据不一致'
    UNION ALL
    SELECT 'DI004', 1, '币种映射正常'
    UNION ALL
    SELECT 'DI005', 1, '时间一致'
),
pattern_analysis AS (
    SELECT
        CASE
            WHEN SUM(CASE WHEN rule_id = 'DI001' THEN result_value ELSE 0 END) = 0
             AND SUM(CASE WHEN rule_id = 'DI002' THEN result_value ELSE 0 END) = 0
            THEN 'no_voucher_no_history'

            WHEN SUM(CASE WHEN rule_id = 'DI001' THEN result_value ELSE 0 END) = 1
             AND SUM(CASE WHEN rule_id = 'DI002' THEN result_value ELSE 0 END) = 1
            THEN 'has_voucher_has_history'

            WHEN SUM(CASE WHEN rule_id = 'DI001' THEN result_value ELSE 0 END) = 0
             AND SUM(CASE WHEN rule_id = 'DI002' THEN result_value ELSE 0 END) = 1
            THEN 'no_voucher_has_history'

            WHEN SUM(CASE WHEN rule_id = 'DI003' THEN result_value ELSE 0 END) = 0
            THEN 'data_inconsistency'

            ELSE 'unknown_pattern'
        END as pattern_key
    FROM rule_results
)
SELECT
    p.pattern_key,
    r.root_cause_category,
    r.detailed_analysis,
    r.fix_suggestions,
    r.confidence_score
FROM pattern_analysis p
LEFT JOIN reasoning_conclusions r ON p.pattern_key = r.pattern_key;

-- ========================================
-- 使用说明和测试
-- ========================================

-- 示例：智能推理科目01018114的总分不平原因
-- 步骤1: 执行各项规则检查
-- 步骤2: 组合结果形成模式
-- 步骤3: 匹配推理结论
-- 步骤4: 生成详细分析报告

SELECT '✅ 数据驱动推理规则系统创建完成' as 状态;
SELECT
    '系统概览' as 类型,
    COUNT(*) as 规则数量,
    '基于四表数据完整性验证' as 设计理念
FROM data_integrity_rules

UNION ALL

SELECT
    '推理模式',
    COUNT(*),
    '涵盖主要不平原因类型'
FROM reasoning_conclusions;