# 数据库设计

> 版本 0.2 · 2026-10-12 · 实现时以 `prisma/schema.prisma` 为准，两者不一致时先改本文再改 schema。

约定：主键 `id` 为 UUID；所有表含 `created_at`、`updated_at`、`created_by`；软删除用 `deleted_at`。名称类字段成对出现：`name_zh`（必填）、`name_en`（可空）。

## 1. 账号与组织

| 表 | 关键字段 | 说明 |
| --- | --- | --- |
| `organization` | `name_zh`, `name_en`, `type`（internal / customer / supplier / factory / research）, `region`, `country` | 内部公司本身也是一个 organization |
| `user` | `org_id`, `email`, `phone`, `password_hash`, `display_name`, `status`, `totp_secret` | |
| `user_role` | `user_id`, `role`（见需求文档角色代码） | 一人可多角色 |
| `invitation` | `email`, `org_id`, `role`, `project_id?`, `token_hash`, `expires_at`, `accepted_at` | 外部用户只能经邀请注册 |
| `session` | `user_id`, `token_hash`, `expires_at`, `ip`, `user_agent` | |
| `contact` | `org_id`, `name`, `title`, `email`, `phone` | 未开通账号的联系人 |

## 2. 材料情报

| 表 | 关键字段 |
| --- | --- |
| `material` | `code`（内部编号 HRJK-01-001，唯一，见需求 FR-205）, `code_class`（01 金属 / 02 高分子 / 03 生物材料 / 04 核心部件）, `name_zh`, `name_en`, `category`（金属 / 高分子 / 陶瓷 / 复合 / 生物衍生 / 核心部件）, `grade`, `spec_level`, `key_properties`（JSON）, `localization_rate`, `monopoly_flag`, `market_size_wan_cny`, `growth_3y`, `forecast_3y`, `notes` |
| `device_product` | `domain`（心血管 / 神经介入 / 骨科 / 其他耗材）, `name_zh`, `name_en`, `registration_class` |
| `material_device` | `material_id`, `device_product_id`, `role_note` |
| `material_supplier` | `material_id`, `org_id`, `is_domestic`, `form`（丝 / 管 / 棒 / 板 / 粉 / 粒料等）, `size_range`（文本，如“Φ0.03–0.5 mm”）, `standard_codes`（文本数组）, `typical_properties`（JSON：param_key → 值与单位）, `applications`, `note` |
| `customer_part` | `customer_org_id`, `customer_part_no`（客户自己的物料号）, `material_id`, `name`, `spec_text`（如 0.0012″）；(`customer_org_id`, `customer_part_no`) 唯一 |
| `material_code_seq` | `code_class`, `last_no`（生成内部编号用，事务内加锁递增） |
| `report` | `title`, `category`, `tags`, `file_id`, `body_text`（用于检索） |
| `report_material` | `report_id`, `material_id` |
| `certificate` | `org_id`, `material_id?`, `type`, `number`, `issuer`, `valid_from`, `valid_to`, `file_id` |

## 3. 技术参数库（三层结构）

```
standard_doc ─1:N─► standard_param ◄─N:M─ spec_template_item ─N:1─► spec_template（材料 + 器械产品）
                                                ▲                         ▲
                                                │ 来源条目（可空）          │ 基于（可空）
                                       customer_spec_item ─N:1─► customer_spec（客户 + 项目 + 版本）
                                                                          ├─1:N─► customer_spec_variant（客户物料号）
                                                                          └─1:N─► benchmark_lot ─1:N─► benchmark_value
```

`customer_spec_item.variant_id` 指向同一要求单下的 `customer_spec_variant`，为空表示所有物料号共用。

### 3.0 单位换算

| 表 | 关键字段 | 说明 |
| --- | --- | --- |
| `unit` | `code`（如 `in`、`mm`、`um`、`MPa`、`ksi`、`psi`、`kg`、`lbf`、`N`、`degC`）, `quantity`（length / stress / force / temperature / ratio …）, `to_base_factor`, `to_base_offset` | 每个物理量一个基准单位（mm、MPa、N、℃）；种子数据随迁移提交 |

所有带数值的条目（`standard_param`、`spec_template_item`、`customer_spec_item`、`benchmark_value`）都保存原始 `unit` 与原始数值，另存 `value_min_base`、`value_max_base`（换算到基准单位），比较与检索只用 `_base` 字段。

### 3.1 第一层：标准与条款参数

| 表 | 关键字段 | 说明 |
| --- | --- | --- |
| `standard_doc` | `code`（如 ASTM F2063-18）, `title_zh`, `title_en`, `region`（CN / US / EU / INTL）, `issuer`, `status`（current / withdrawn / superseded）, `published_on`, `effective_on`, `superseded_by_id?`, `file_id`, `license_note` | PDF 仅内部可见 |
| `standard_param` | `standard_doc_id`, `material_id?`, `param_key`（规范化键，如 `tensile_strength`）, `name_zh`, `name_en`, `requirement_type`（min / max / range / equals / text）, `value_min`, `value_max`, `value_text`, `unit`, `test_method`, `clause`（出处条款，如“5.3.2”）, `condition_note`（适用条件）, `review_status`（pending / published / rejected）, `reviewed_by`, `reviewed_at`, `extract_source`（manual / deepseek）, `extract_batch` | 只有 `published` 可被模板引用 |

### 3.2 第二层：应用指标模板

| 表 | 关键字段 | 说明 |
| --- | --- | --- |
| `spec_template` | `material_id`, `device_product_id`, `name`（如“镍钛丝 · 封堵器”）, `version`, `status`（draft / active / archived）, `owner_id` | 同一材料 + 器械产品只能有一个 active 版本 |
| `spec_template_item` | `template_id`, `seq`, `param_key`, `name_zh`, `requirement_type`, `value_min`, `value_max`, `value_text`, `unit`, `test_method`, `merge_rule`（strictest / pick_one / manual）, `note` | 条目最终值 |
| `spec_template_item_source` | `template_item_id`, `standard_param_id` | 一个条目可引用多条标准参数 |

### 3.3 第三层：客户指标要求单

| 表 | 关键字段 | 说明 |
| --- | --- | --- |
| `customer_spec` | `customer_org_id`, `project_id`, `template_id?`, `template_version?`, `customer_doc_no`, `customer_doc_rev`, `version`, `status`（draft / in_approval / effective / superseded）, `approval_id?`, `confidentiality`（默认 confidential）, `doc_completeness`（complete / to_supplement / not_provided）, `handoff_status`（received / submitted_upstream / upstream_confirmed）, `source_file_id?` | 仅项目成员可见；`template_id` 为空表示直接录入 |
| `customer_spec_variant` | `customer_spec_id`, `seq`, `customer_part_id`, `name`, `shape`（round_wire / flat_wire / tube / rod / other）, `condition`（如 冷拉态 / 直退火态 / 去应力态）, `annual_qty`, `annual_qty_unit`（m / kg / 件） | 一份要求单可有多个物料号 |
| `customer_spec_upstream` | `customer_spec_id`, `upstream_org_id`, `submitted_at`, `confirmed_at?`, `note` | 记录要求单提交给了哪家上游 |
| `customer_spec_item` | `customer_spec_id`, `variant_id?`, `seq`, `template_item_id?`, `origin`（inherited / tightened / added / removed）, `category`（appearance / packaging / chemistry / dimension / mechanical / thermal / corrosion / microstructure / general …）, `part`（whole / core / sheath，默认 whole）, `param_key`, `name_zh`, `requirement_type`（min / max / range / equals / text）, `value_min`, `value_max`, `value_text`, `unit`, `value_min_base`, `value_max_base`, `test_method`, `inspection_equipment`, `sampling_plan`, `basis_file_id?`, `basis_note` | `variant_id` 为空表示所有物料号共用；`origin = added` 或直接录入时 `template_item_id` 为空 |
| `benchmark_lot` | `customer_spec_id`, `kind`（incumbent 对标来料 / sample 我方样品）, `supplier_org_id?`, `supplier_name_text`, `lot_no`（炉号 / 批号）, `origin_country`, `melt_method`, `report_no`, `report_file_id?`, `tested_on`, `variant_id?` | 对标批次或我方样品的一次检测记录 |
| `benchmark_value` | `benchmark_lot_id`, `param_key`, `part`, `value`, `value_text`, `unit`, `value_base` | 与要求单条目按 (`param_key`, `part`, `variant_id`) 对齐比较 |

规则：

- 生效后的要求单不可修改，改动必须新建版本。
- 化学成分条目的 `param_key` 统一为 `chem_<元素小写>`（如 `chem_ni`、`chem_ti`、`chem_o`），余量写 `requirement_type = text`、`value_text = 余量`。
- 对标值是否满足指标由系统按 `_base` 字段计算，不存结果。
- 比较功能按 `param_key` 对齐两份要求单 / 模板的条目。
- 标准参数被修改或标准被废止时，可通过引用关系找出受影响的模板与要求单（提醒功能在第二版）。

## 4. 客户、项目与协作

| 表 | 关键字段 |
| --- | --- |
| `account_team` | `org_id`, `user_id`, `is_owner`（客户组织的负责销售与团队；销售只能看到自己所在 account_team 的客户（需求 3 节 `sales` 数据范围），每个客户恰有一名 `is_owner = true`） |
| `customer_profile` | `org_id`, `product_lines`, `current_materials`（JSON：材料 + 现供应商） |
| `follow_up` | `org_id`, `user_id`, `happened_at`, `content` |
| `opportunity` | `org_id`, `material_id`, `annual_qty`, `qty_unit`, `est_amount_cny`, `stage`, `owner_id` |
| `project` | `name`, `type`（customer / research / internal）, `service_type?`（rd_and_supply / supply_mature / supply_developed，客户项目必填）, `org_id?`, `opportunity_id?`, `stage`, `owner_id` |
| `upstream_proposal` | `project_id`, `customer_spec_id?`, `upstream_org_id`, `feasibility`（feasible / needs_validation / not_feasible）, `plan_file_id?`, `quote_amount_wan_cny`, `duration_months`, `received_on`, `note` | 上游方案与报价，一个项目可有多家 |
| `project_stage_log` | `project_id`, `from_stage`, `to_stage`, `reason`, `changed_by` |
| `project_member` | `project_id`, `user_id`, `role_in_project` |
| `task` | `project_id`, `title`, `assignee_id`, `due_on`, `status` |
| `milestone` | `project_id`, `title`, `due_on`, `done_at`, `source_type?`（contract_milestone / contract_payment）, `source_id?` | 由合同节点生成的里程碑随源记录同步 |
| `meeting_note` | `project_id`, `held_at`, `attendees`, `content` |
| `discussion` / `discussion_post` | `project_id`, `title` / `discussion_id`, `author_id`, `body`, `mentions`, `file_ids` |
| `notification` | `user_id`, `type`, `ref_type`, `ref_id`, `read_at`, `emailed_at` |

## 5. 合同登记

| 表 | 关键字段 |
| --- | --- |
| `contract` | `contract_no`, `title`, `direction`（upstream_rd 委托上游研发 / customer_supply 客户采购供货 / other）, `type`（rd / supply / nda / other）, `party_a_org_id`, `party_b_org_id`, `project_id?`, `material_id?`, `owner_id`, `total_amount_wan_cny`, `unit_price_wan_cny?`, `price_unit`（如 kg）, `quantity?`, `signed_on?`, `valid_from`, `valid_to`, `status`（draft / revising / signed / completed / terminated）, `deliverables`, `ip_terms`, `confidentiality_terms`, `penalty_terms`, `note` |
| `contract_payment` | `contract_id`, `seq`, `amount_wan_cny`, `due_on`, `paid_on?`, `status`（pending / paid / overdue） |
| `contract_milestone` | `contract_id`, `seq`, `content`, `due_on`, `done_on?`, `deliverable` |
| `contract_file` | `contract_id`, `file_id`, `label`（如“0914 修订”“盖章版”） |

规则：合同附件的 `file.confidentiality` 固定为 `confidential`；付款与进度节点写入或修改时同步生成 / 更新 `milestone`（`source_type`、`source_id`）。

## 6. 审批、文件与审计

| 表 | 关键字段 |
| --- | --- |
| `approval_flow` | `type`（project_init / quote / sample / nda / customer_spec）, `steps`（JSON：审批人或角色列表） |
| `approval` | `flow_type`, `ref_type`, `ref_id`, `applicant_id`, `status`, `current_step` |
| `approval_action` | `approval_id`, `step`, `actor_id`, `decision`, `comment` |
| `file` | `storage_key`, `filename`, `mime`, `size`, `sha256`, `confidentiality`（public / project / confidential）, `owner_type`, `owner_id`, `version` |
| `audit_log` | `actor_id`, `action`, `target_type`, `target_id`, `ip`, `detail`（JSON）, `at` |
