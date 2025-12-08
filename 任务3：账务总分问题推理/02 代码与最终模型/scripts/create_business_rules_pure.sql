-- ========================================
-- 纯业务规则知识库（完全基于规格说明书）
-- 来源: IBS_PMO016_功能规格说明书_清算总账.docx
-- 提取日期: 2025-11-09
-- 独立性: 完全独立于financial_data.db，可复用于任何银行系统
-- ========================================

-- ========================================
-- 表1: 业务规则主表
-- ========================================
CREATE TABLE IF NOT EXISTS business_rules (
    rule_id VARCHAR PRIMARY KEY,
    rule_category VARCHAR,        -- 分类：交易核算分离/总分核对/账务平衡/异常处理等
    rule_title VARCHAR,
    rule_content TEXT,
    source_document VARCHAR,
    source_paragraph INTEGER,     -- 文档段落号（可追溯）
    applies_to_transaction_type VARCHAR,  -- 适用交易类型：联机/手工/批量/外围
    created_date DATE
);

-- ========================================
-- 表2: 核算异常处理规则表
-- ========================================
CREATE TABLE IF NOT EXISTS exception_handling_rules (
    exception_type VARCHAR,
    transaction_type VARCHAR,     -- 联机/手工/批量
    exception_description TEXT,
    handling_action VARCHAR,      -- 处理动作：拒绝/警告+垫平/直接垫平
    warning_required BOOLEAN,
    transaction_rejected BOOLEAN,
    auto_padding_enabled BOOLEAN,
    source_paragraph INTEGER,
    PRIMARY KEY (exception_type, transaction_type)
);

-- ========================================
-- 表3: 垫平机制规则表
-- ========================================
CREATE TABLE IF NOT EXISTS padding_mechanism_rules (
    rule_id VARCHAR PRIMARY KEY,
    rule_description TEXT,
    source_paragraph INTEGER
);

-- ========================================
-- 表4: 总分核对规则表
-- ========================================
CREATE TABLE IF NOT EXISTS reconciliation_rules (
    rule_id VARCHAR PRIMARY KEY,
    reconciliation_type VARCHAR,  -- 总分核对/账卡核对/账挂核对等
    rule_description TEXT,
    execution_timing VARCHAR,     -- 日终/月终/年终
    failure_action VARCHAR,       -- 不平时的处理动作
    source_paragraph INTEGER
);

-- ========================================
-- 表5: 子系统接口规则表
-- ========================================
CREATE TABLE IF NOT EXISTS subsystem_interface_rules (
    subsystem_name VARCHAR PRIMARY KEY,
    interface_description TEXT,
    data_provision_timing VARCHAR,
    reconciliation_requirement TEXT,
    source_paragraph INTEGER
);

-- ========================================
-- 填充数据：核心业务规则
-- ========================================

-- 规则BR001: 交易核算分离原则（段落312）
INSERT INTO business_rules VALUES (
    'BR001',
    '交易核算分离',
    '交易核算分离原则',
    '交易核算分离是指交易发生时核算出现异常不会影响交易的正常完成。核算异常采用自动垫平方式处理，事后由用户人工跟进，并对垫平记录进行核销处理。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    312,
    'ALL',
    CURRENT_DATE
);

-- 规则BR002: 遵循交易核算分离的总原则（段落310）
INSERT INTO business_rules VALUES (
    'BR002',
    '记账处理原则',
    '记账处理总原则',
    '记账处理的总原则是实时更新客户分户、内部户，检查每笔交易整套会计分录的平衡性并生成会计传票。系统提供准实时的总账加工方式，提供总账数据的准实时查询功能；日终再根据当日汇总的交易传票进行再次加工，对准实时的总账数据进行核对检查。遵循交易核算分离原则，即核算出现异常不会影响交易的正常完成。核算异常采用自动通过核算异常科目垫平处理。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    310,
    'ALL',
    CURRENT_DATE
);

-- 规则BR003: 总分核对规则-内部户（段落504）
INSERT INTO business_rules VALUES (
    'BR003',
    '总分核对',
    '内部户与总账余额核对',
    '日终时，根据科目、机构、货币汇总内部户余额与相应的总账余额核对，如果不等，则出总分不平表提示用户。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    504,
    '批量',
    CURRENT_DATE
);

-- 规则BR004: 总分核对规则-分户账转换（段落502）
INSERT INTO business_rules VALUES (
    'BR004',
    '总分核对',
    '分户账转换总账后核对',
    '将分户账转换总账后的余额与对应的实际总账余额进行核对，如果不等，则出总分不平报表提示用户。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    502,
    '批量',
    CURRENT_DATE
);

-- 规则BR005: 借贷记账法原则
INSERT INTO business_rules VALUES (
    'BR005',
    '记账原则',
    '借贷记账法',
    '表内科目的记账采用借贷记账法，借贷记账法是根据复式记账原理，按照"有借必有贷，借贷必相等"的记账原则。表内科目的记账要求为按照账务机构、货币、起息日期借贷平衡。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    NULL,
    'ALL',
    CURRENT_DATE
);

-- 规则BR006: 账务平衡检查（段落59）
INSERT INTO business_rules VALUES (
    'BR006',
    '账务平衡检查',
    '总账数据账务平衡检查',
    '系统对总账数据进行账务平衡检查，包括总账数据平衡检查、总分核对、账卡核对、账挂核对、日终零余额检查、行内往来科目余额检查、或有资产或有负债平衡检查。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    59,
    '批量',
    CURRENT_DATE
);

-- 规则BR007: 国结系统特殊规则（段落55）
INSERT INTO business_rules VALUES (
    'BR007',
    '外围系统接口',
    '国结系统不遵循交易核算分离',
    '在外围成账的外围系统（如国结系统）则将拆分好的分录传票信息送到核心；国结系统不遵循交易核算分离原则，即核算出现异常如科目状态异常或内部户异常，交易拒绝，返回失败信息给外围系统。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    55,
    '外围',
    CURRENT_DATE
);

-- 规则BR008: 核心系统成账方式（段落515）
INSERT INTO business_rules VALUES (
    'BR008',
    '外围系统接口',
    '核心系统成账方式',
    '核心系统成账方式，即外围系统将交易信息发送到核心系统，通过核心的会计引擎拆分交易的会计传票信息。该方式遵循核心的交易核算分离机制，即核算出现异常如科目状态异常或内部户异常，交易不拒绝，进行核算异常科目垫平处理，联机可以通过总账准实时余额和总账历史交易明细查询核算异常科目垫平信息，日终生成核算异常科目垫平清单。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    515,
    '外围',
    CURRENT_DATE
);

-- 规则BR009: 外围系统成账方式（段落516）
INSERT INTO business_rules VALUES (
    'BR009',
    '外围系统接口',
    '外围系统成账方式',
    '外围系统成账方式，即外围系统（如国结系统）自行生成交易会计传票信息，传送到核心总账系统。核心需要对会计分录中的外部账户和内部户进行相关合法性检查和账务平衡检查。该模式不遵循交易核算分离原则，即核算出现异常如科目状态异常或内部户异常，交易拒绝，返回失败信息给外围系统。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    516,
    '外围',
    CURRENT_DATE
);

-- 规则BR010: 日终生成垫平清单（段落484）
INSERT INTO business_rules VALUES (
    'BR010',
    '核算异常垫平',
    '日终生成核算异常垫平清单',
    '日终，系统生成当日核算异常科目垫平明细清单，供用户跟进。',
    'IBS_PMO016_功能规格说明书_清算总账.docx',
    484,
    '批量',
    CURRENT_DATE
);

-- ========================================
-- 填充数据：异常处理规则（段落314-328）
-- ========================================

-- 联机交易异常处理规则
INSERT INTO exception_handling_rules VALUES
('科目属性异常', '联机',
 '非底层科目、科目状态"待生效"、"注销"',
 '警告+垫平', TRUE, FALSE, TRUE, 314),

('内部户异常', '联机',
 '余额方向不符、发生额方向不符、内部户状态"销户"；内部户停用状态，允许往余额为0方向交易，往余额增大方向则垫平',
 '警告+垫平', TRUE, FALSE, TRUE, 315),

('交易借贷不平', '联机',
 '单笔交易借贷方不平衡',
 '警告+垫平', TRUE, FALSE, TRUE, 316),

('挂销账异常', '联机',
 '挂销账处理出现异常',
 '拒绝', FALSE, TRUE, FALSE, 317),

('内部户余额超限', '联机',
 '内部户余额超过限额',
 '拒绝', FALSE, TRUE, FALSE, 318);

-- 手工记账异常处理规则
INSERT INTO exception_handling_rules VALUES
('科目属性异常', '手工',
 '非底层科目、总账记录不存在且不允许自动生成总账、发生额方向不符、科目状态"待生效"、"注销"',
 '拒绝', FALSE, TRUE, FALSE, 320),

('内部户异常', '手工',
 '余额方向不符、发生额方向不符、内部户状态"销户"；内部户停用状态，允许往余额为0方向交易，往余额增大方向则拒绝',
 '拒绝', FALSE, TRUE, FALSE, 321),

('交易借贷不平', '手工',
 '手工记账借贷不平衡',
 '拒绝', FALSE, TRUE, FALSE, 322),

('挂销账异常', '手工',
 '挂销账处理出现异常',
 '拒绝', FALSE, TRUE, FALSE, 323),

('内部户余额超限', '手工',
 '内部户余额超过限额',
 '拒绝', FALSE, TRUE, FALSE, 324);

-- 日终批量交易异常处理规则
INSERT INTO exception_handling_rules VALUES
('科目属性异常', '批量',
 '非底层科目、总账记录不存在且不允许自动生成总账、发生额方向不符、科目状态"待生效"、"注销"',
 '直接垫平', TRUE, FALSE, TRUE, 326),

('内部户异常', '批量',
 '余额方向不符、发生额方向不符、内部户状态"销户"；内部户停用状态，允许往余额为0方向交易，往余额增大方向则垫平',
 '警告+垫平', TRUE, FALSE, TRUE, 327),

('交易借贷不平', '批量',
 '批量处理交易借贷不平衡',
 '警告+垫平', TRUE, FALSE, TRUE, 328);

-- ========================================
-- 填充数据：垫平机制规则（段落330-336）
-- ========================================

INSERT INTO padding_mechanism_rules VALUES
('PAD001', '只在原交易机构垫平。', 331),
('PAD002', '按照机构、币种进行垫平。', 332),
('PAD003', '在垫平传票中注明核算错误原因，登记原科目号及顺序号信息。', 333),
('PAD004', '核算异常垫平科目的余额信息和交易明细可通过总账准实时余额查询和总账历史交易明细查询获取。', 334),
('PAD005', '机构关门增加对该机构核算异常垫平科目的余额为零检查，如果该科目余额不为零，需要授权或拒绝关门（支持参数配置）。', 335),
('PAD006', '日终生成机构核算异常科目情况清单。', 336);

-- ========================================
-- 填充数据：总分核对规则
-- ========================================

INSERT INTO reconciliation_rules VALUES
('RECON001', '总分核对',
 '将客户分户账的余额与其对应的总账余额进行比较。目前子系统有：活期存款子系统（DD）、定期存款子系统（TD）、同业子系统（IB）、公共子系统费用模块（FEES）、本汇票模块（PN）、股金管理子系统（EQ）。',
 '日终', '出总分不平报表提示用户', 496),

('RECON002', '总分核对-AIR/AIP',
 '每个分户账所涉及的A.I.R(应收利息)和A.I.P(应付利息)、现金尾箱、凭证亦需进行总分核对。',
 '日终', '出总分不平报表', 497),

('RECON003', '账挂核对',
 '日终检查内部户在挂销账登记簿中的挂账余额与内部户分户余额是否一致，如果不一致则生成账挂异常报表。',
 '日终', '生成账挂异常报表', 506),

('RECON004', '账卡核对',
 '日终检查核心系统内各子系统记录的卡片金额与内部户分户余额是否一致，如果不一致则生成账卡异常报表。',
 '日终', '生成账卡异常报表', 508),

('RECON005', '或有资产或有负债平衡检查',
 '根据或有资产或有负债参数表，检查或有资产与对应的或有负债的余额是否金额相等、借贷相反。如果异常，生成或有资产或有负债平衡异常报表。',
 '日终', '生成平衡异常报表', 511),

('RECON006', '总账数据横向平衡检查',
 '检查每个科目的横向平衡，即（当日贷方余额 – 当日借方余额 – 上日贷方余额 + 上日借方余额 – 当日贷发生额 + 当日借方发生额）是否为0。如果异常，则生成异常报表。',
 '日终', '生成异常报表', 492),

('RECON007', '总账数据纵向平衡检查',
 '分机构、币种检查复式记账科目总账的纵向平衡，即上日借贷方余额合计是否相等、本日借贷方发生额合计是否相等、本日借贷方余额合计是否相等。如果异常，按照机构、传票流水号，检查机构传票的借贷平衡情况，如果不平则生成流水平衡异常报表。',
 '日终', '生成流水平衡异常报表', 493),

('RECON008', '日终零余额检查',
 '机构关门检查，系统自动检查日终为零的内部户余额情况，如果余额不为零，显示内部户余额不为0清单供主管审阅，并控制机构需要授权或拒绝关门（支持参数配置）。',
 '日终', '授权或拒绝关门', 487),

('RECON009', '行内往来科目轧差检查',
 '日终批次处理检查全行行内往来科目余额轧差为0的情况，如果不为0，系统对每套交易流水传票内的行内往来科目进行平衡检查，不平则提供异常报表。',
 '日终', '生成异常报表', 485);

-- ========================================
-- 填充数据：子系统接口规则
-- ========================================

INSERT INTO subsystem_interface_rules VALUES
('存款子系统',
 '存款业务涉及的内部户其合法性及余额更新、挂销账账务处理需要会计信息子系统负责。',
 '日终',
 '日终存款子系统提供存款分户余额资料进行总分核对检查。',
 33),

('存放同业子系统',
 '存放同业业务涉及的内部户其合法性及余额更新、挂销账账务处理需要会计信息子系统负责。',
 '日终',
 '日终存放同业子系统提供存款分户余额资料进行总分核对检查。',
 34),

('国结系统',
 '核心负责国结系统的对公外汇买卖业务、外币汇款业务核算涉及的内部户的开立和维护。国结系统的对公外汇买卖业务、外币汇款业务交易发生生成会计传票，发送给核心记账。',
 '实时',
 '核心对这些会计传票分录进行借贷平衡检查，日终发送给大总账系统。核心提供传票分录记账成功对账清单，供国结系统自行下载进行对账。',
 40),

('业务平台-费用管理',
 '现金模块业务涉及的内部户其合法性及余额更新、挂销账账务处理需要会计信息子系统负责。',
 '日终',
 '费用管理模块的费用明细日终提供给会计信息子系统进行总分核对。',
 32),

('业务平台-现金模块',
 '现金模块业务涉及的内部户其合法性及余额更新、挂销账账务处理需要会计信息子系统负责。',
 '日终',
 '现金模块的登记簿信息日终提供给会计信息子系统进行账卡核对。',
 32);

-- ========================================
-- 创建查询视图（纯业务逻辑，不涉及具体数据）
-- ========================================

-- 视图1: 异常处理决策矩阵
CREATE OR REPLACE VIEW v_exception_handling_matrix AS
SELECT
    exception_type AS 异常类型,
    MAX(CASE WHEN transaction_type = '联机' THEN handling_action END) AS 联机处理,
    MAX(CASE WHEN transaction_type = '手工' THEN handling_action END) AS 手工处理,
    MAX(CASE WHEN transaction_type = '批量' THEN handling_action END) AS 批量处理
FROM exception_handling_rules
GROUP BY exception_type
ORDER BY exception_type;

-- 视图2: 垫平机制完整规则
CREATE OR REPLACE VIEW v_padding_mechanism_complete AS
SELECT
    rule_id,
    rule_description,
    source_paragraph
FROM padding_mechanism_rules
ORDER BY rule_id;

-- 视图3: 总分核对规则汇总
CREATE OR REPLACE VIEW v_reconciliation_summary AS
SELECT
    rule_id,
    reconciliation_type,
    rule_description,
    execution_timing,
    failure_action
FROM reconciliation_rules
ORDER BY rule_id;

-- ========================================
-- 数据验证和统计
-- ========================================

SELECT '✅ 纯业务规则知识库创建完成（完全独立于数据库）' AS 状态;

SELECT
    '核心业务规则' AS 类型, COUNT(*) AS 数量, '段落312, 310, 504等' AS 来源
FROM business_rules
UNION ALL
SELECT '异常处理规则', COUNT(*), '段落314-328'
FROM exception_handling_rules
UNION ALL
SELECT '垫平机制规则', COUNT(*), '段落330-336'
FROM padding_mechanism_rules
UNION ALL
SELECT '总分核对规则', COUNT(*), '段落496-493'
FROM reconciliation_rules
UNION ALL
SELECT '子系统接口规则', COUNT(*), '段落32-40'
FROM subsystem_interface_rules;

-- 显示异常处理决策矩阵
SELECT '异常处理决策矩阵：' AS 说明;
SELECT * FROM v_exception_handling_matrix;

-- 显示垫平机制核心规则
SELECT '核算异常垫平机制（6条核心规则）：' AS 说明;
SELECT * FROM v_padding_mechanism_complete;

-- ========================================
-- 使用说明和示例查询
-- ========================================

-- 示例1: 查询某种异常在不同交易类型下的处理方式
-- SELECT * FROM exception_handling_rules
-- WHERE exception_type = '科目属性异常';

-- 示例2: 查询所有需要自动垫平的异常
-- SELECT exception_type, transaction_type
-- FROM exception_handling_rules
-- WHERE auto_padding_enabled = TRUE;

-- 示例3: 查询外围系统的接口规则
-- SELECT * FROM subsystem_interface_rules
-- WHERE subsystem_name LIKE '%国结%';

-- 示例4: 查询交易核算分离相关的所有规则
-- SELECT * FROM business_rules
-- WHERE rule_category = '交易核算分离';
