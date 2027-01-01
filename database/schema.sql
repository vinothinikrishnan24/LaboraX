-- ============================================================================
-- LaboraX MySQL 8.x Schema & Idempotent Seed Data
-- Character set: utf8mb4 / utf8mb4_unicode_ci (preserves subscripts, µ, ·)
-- Single-user scientific laboratory workspace (no login table required).
-- ============================================================================

CREATE DATABASE IF NOT EXISTS laborax
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE laborax;

-- ----------------------------------------------------------------------------
-- Table: chemicals
-- Verified reagent reference library plus optional researcher-added custom items.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chemicals (
  id BIGINT NOT NULL AUTO_INCREMENT,
  name VARCHAR(180) NOT NULL,
  short_name VARCHAR(80) NULL,
  formula VARCHAR(120) NOT NULL,
  formula_display VARCHAR(120) NOT NULL,
  cas_number VARCHAR(40) NULL,
  category VARCHAR(120) NOT NULL,
  description VARCHAR(255) NULL,
  molecular_weight DECIMAL(12,4) NOT NULL,
  n_factor DECIMAL(8,4) NULL,
  n_factor_note VARCHAR(255) NULL,
  eq_weight DECIMAL(12,4) NULL,
  source_name VARCHAR(120) NOT NULL,
  source_citation VARCHAR(255) NULL,
  is_verified TINYINT(1) NOT NULL DEFAULT 1,
  is_favorite TINYINT(1) NOT NULL DEFAULT 0,
  is_custom TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_chemicals_cas_number (cas_number),
  KEY idx_chemicals_name (name),
  KEY idx_chemicals_formula (formula),
  KEY idx_chemicals_category (category),
  KEY idx_chemicals_favorite (is_favorite)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- Table: calculation_history
-- Stores completed Molarity, Normality, Mass, and Volume calculations.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS calculation_history (
  id BIGINT NOT NULL AUTO_INCREMENT,
  calc_type ENUM('molarity','normality','mass','volume') NOT NULL,
  title VARCHAR(200) NOT NULL,
  chemical_id BIGINT NULL,
  chemical_name VARCHAR(180) NULL,
  formula_display VARCHAR(120) NULL,
  inputs_json JSON NOT NULL,
  result_value DECIMAL(20,6) NOT NULL,
  result_unit VARCHAR(32) NOT NULL,
  secondary_value VARCHAR(80) NULL,
  result_json JSON NOT NULL,
  steps_json JSON NOT NULL,
  notes TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_history_calc_type (calc_type),
  KEY idx_history_chemical_id (chemical_id),
  KEY idx_history_created_at (created_at),
  CONSTRAINT fk_history_chemical
    FOREIGN KEY (chemical_id) REFERENCES chemicals (id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- Table: saved_templates
-- Reusable laboratory stock and buffer preparation presets.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS saved_templates (
  id BIGINT NOT NULL AUTO_INCREMENT,
  name VARCHAR(200) NOT NULL,
  calc_type ENUM('molarity','normality','mass','volume') NOT NULL,
  chemical_id BIGINT NULL,
  summary_text VARCHAR(200) NOT NULL,
  inputs_json JSON NOT NULL,
  is_bookmarked TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_templates_calc_type (calc_type),
  KEY idx_templates_chemical_id (chemical_id),
  KEY idx_templates_bookmarked (is_bookmarked),
  CONSTRAINT fk_templates_chemical
    FOREIGN KEY (chemical_id) REFERENCES chemicals (id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- Table: user_settings
-- Single-row workspace preferences (id is constrained to 1).
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_settings (
  id TINYINT NOT NULL DEFAULT 1,
  researcher_name VARCHAR(120) NOT NULL DEFAULT 'Lab Researcher',
  researcher_role VARCHAR(180) NOT NULL DEFAULT 'Research Lab Workspace',
  dark_mode TINYINT(1) NOT NULL DEFAULT 0,
  default_volume_unit ENUM('uL','mL','L') NOT NULL DEFAULT 'mL',
  default_mass_unit ENUM('ug','mg','g','kg') NOT NULL DEFAULT 'g',
  api_base_url VARCHAR(255) NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT chk_user_settings_singleton CHECK (id = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Idempotent Seed Data
-- ============================================================================

-- 1. Verified chemicals (36 records matching database/seed_chemicals.json)
INSERT IGNORE INTO chemicals (
  id, name, short_name, formula, formula_display, cas_number, category,
  description, molecular_weight, n_factor, n_factor_note, eq_weight,
  source_name, source_citation, is_verified, is_favorite, is_custom
) VALUES
  (1, 'Sodium Chloride', 'NaCl', 'NaCl', 'NaCl', '7647-14-5', 'Salts & Electrolytes', 'High-purity ionic salt used for physiological saline, PBS, and osmotic balance.', 58.4400, 1.0000, 'Monovalent ionic salt (1 mol Na⁺ / 1 mol Cl⁻ per formula unit)', 58.4400, 'IUPAC', 'IUPAC Standard Atomic Weights (Na=22.990, Cl=35.45)', 1, 1, 0),
  (2, 'Indole-3-acetic Acid', 'IAA', 'C10H9NO2', 'C₁₀H₉NO₂', '87-51-4', 'Plant Growth Regulators', 'Naturally occurring auxin hormone used in plant tissue culture and rooting media.', 175.1800, NULL, 'Not typically used in normality calculations (specify n based on titration reaction)', NULL, 'PubChem', 'PubChem CID 802 · Indole-3-acetic acid (MW 175.18 g/mol)', 1, 1, 0),
  (3, 'Sulfuric Acid', 'H2SO4', 'H2SO4', 'H₂SO₄', '7664-93-9', 'Acids', 'Strong diprotic mineral acid used in titrations, pH adjustment, and acid digestion.', 98.0800, 2.0000, 'Diprotic acid: donates 2 H⁺ ions per molecule in complete neutralization', 49.0400, 'IUPAC', 'IUPAC Standard Atomic Weights (H₂SO₄, MW 98.08 g/mol)', 1, 0, 0),
  (4, 'Tris Base (Tromethamine)', 'Tris', 'C4H11NO3', 'C₄H₁₁NO₃', '77-86-1', 'Buffers', 'Primary biological buffer base (pKa 8.06 at 25 °C) for Tris-HCl, TAE, and TBE buffers.', 121.1400, 1.0000, 'Monobasic amine buffer (accepts 1 H⁺ ion per molecule)', 121.1400, 'PubChem', 'PubChem Compound Summary · Tromethamine (CAS 77-86-1)', 1, 0, 0),
  (5, 'Hydrochloric Acid', 'HCl', 'HCl', 'HCl', '7647-01-0', 'Acids', 'Strong monoprotic mineral acid used for titrations, pH adjustment, and buffer prep.', 36.4600, 1.0000, 'Monoprotic acid: donates 1 H⁺ ion per molecule', 36.4600, 'IUPAC', 'IUPAC Standard Atomic Weights (HCl, MW 36.46 g/mol)', 1, 0, 0),
  (6, 'Sodium Hydroxide', 'NaOH', 'NaOH', 'NaOH', '1310-73-2', 'Bases', 'Strong monoprotic base used for acid-base titration and alkaline pH adjustment.', 40.0000, 1.0000, 'Monobasic hydroxide: releases 1 OH⁻ ion per formula unit', 40.0000, 'IUPAC', 'IUPAC Standard Atomic Weights (NaOH, MW 40.00 g/mol)', 1, 0, 0),
  (7, 'Potassium Hydroxide', 'KOH', 'KOH', 'KOH', '1310-58-3', 'Bases', 'Strong monoprotic base for titration, saponification, and tissue culture pH control.', 56.1100, 1.0000, 'Monobasic hydroxide: releases 1 OH⁻ ion per formula unit', 56.1100, 'IUPAC', 'IUPAC Standard Atomic Weights (KOH, MW 56.11 g/mol)', 1, 0, 0),
  (8, 'Potassium Chloride', 'KCl', 'KCl', 'KCl', '7447-40-7', 'Salts & Electrolytes', 'Potassium salt used in PBS, electrode filling solutions, and molecular biology buffers.', 74.5500, 1.0000, 'Monovalent ionic salt (1 mol K⁺ / 1 mol Cl⁻ per formula unit)', 74.5500, 'IUPAC', 'IUPAC Standard Atomic Weights (KCl, MW 74.55 g/mol)', 1, 0, 0),
  (9, 'Magnesium Sulfate Heptahydrate', 'MgSO4·7H2O', 'MgSO4.7H2O', 'MgSO₄·7H₂O', '10034-99-8', 'Salts & Electrolytes', 'Epsom salt hydrate supplying Mg²⁺ and sulfate in plant media and enzyme reactions.', 246.4700, NULL, 'Reaction-dependent (n=2 for divalent Mg²⁺ ionic equivalence or precipitation)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (MgSO₄·7H₂O, MW 246.47 g/mol)', 1, 0, 0),
  (10, 'Magnesium Chloride Hexahydrate', 'MgCl2·6H2O', 'MgCl2.6H2O', 'MgCl₂·6H₂O', '7791-18-6', 'Salts & Electrolytes', 'Hygroscopic Mg²⁺ source essential for PCR buffers, restriction enzymes, and media.', 203.3000, NULL, 'Reaction-dependent (n=2 for divalent Mg²⁺ ionic equivalence)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (MgCl₂·6H₂O, MW 203.30 g/mol)', 1, 0, 0),
  (11, 'Calcium Chloride Dihydrate', 'CaCl2·2H2O', 'CaCl2.2H2O', 'CaCl₂·2H₂O', '10035-04-8', 'Salts & Electrolytes', 'Ca²⁺ source for competent cells, MS media, and biochemical signaling buffers.', 147.0100, NULL, 'Reaction-dependent (n=2 for divalent Ca²⁺ ionic equivalence)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (CaCl₂·2H₂O, MW 147.01 g/mol)', 1, 0, 0),
  (12, 'Potassium Dihydrogen Phosphate', 'KH2PO4', 'KH2PO4', 'KH₂PO₄', '7778-77-0', 'Buffers', 'Monobasic potassium phosphate used with K₂HPO₄ for pH 5.8–8.0 phosphate buffers.', 136.0900, NULL, 'Polyprotic phosphate salt (specify n=1 or n=2 for acid-base titration)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (KH₂PO₄, MW 136.09 g/mol)', 1, 0, 0),
  (13, 'Dipotassium Hydrogen Phosphate', 'K2HPO4', 'K2HPO4', 'K₂HPO₄', '7758-11-4', 'Buffers', 'Dibasic potassium phosphate conjugate base component for phosphate buffer systems.', 174.1800, NULL, 'Polyprotic phosphate salt (specify n=1 or n=2 for acid-base titration)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (K₂HPO₄, MW 174.18 g/mol)', 1, 0, 0),
  (14, 'Disodium Hydrogen Phosphate', 'Na2HPO4', 'Na2HPO4', 'Na₂HPO₄', '7558-79-4', 'Buffers', 'Anhydrous dibasic sodium phosphate used in PBS and standard biological buffers.', 141.9600, NULL, 'Polyprotic phosphate salt (specify n=1 or n=2 for acid-base titration)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (Na₂HPO₄, MW 141.96 g/mol)', 1, 0, 0),
  (15, 'Sodium Dihydrogen Phosphate Monohydrate', 'NaH2PO4·H2O', 'NaH2PO4.H2O', 'NaH₂PO₄·H₂O', '10049-21-5', 'Buffers', 'Monobasic sodium phosphate hydrate paired with Na₂HPO₄ for biological pH control.', 137.9900, NULL, 'Polyprotic phosphate salt (specify n=1 or n=2 for acid-base titration)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (NaH₂PO₄·H₂O, MW 137.99 g/mol)', 1, 0, 0),
  (16, 'Sodium Bicarbonate', 'NaHCO3', 'NaHCO3', 'NaHCO₃', '144-55-8', 'Buffers', 'Mild alkaline buffer salt for cell culture media, neutralization, and CO₂ systems.', 84.0100, 1.0000, 'Accepts 1 H⁺ ion in complete neutralization to H₂CO₃ / CO₂', 84.0100, 'IUPAC', 'IUPAC Standard Atomic Weights (NaHCO₃, MW 84.01 g/mol)', 1, 0, 0),
  (17, 'Sodium Carbonate', 'Na2CO3', 'Na2CO3', 'Na₂CO₃', '497-19-8', 'Bases', 'Primary standard dibasic carbonate salt used to standardize strong acids.', 105.9900, 2.0000, 'Dibasic carbonate: neutralizes 2 H⁺ ions per formula unit (CO₃²⁻ → H₂CO₃)', 52.9900, 'IUPAC', 'IUPAC Standard Atomic Weights (Na₂CO₃, MW 105.99 g/mol)', 1, 0, 0),
  (18, 'Citric Acid', 'Citric Acid', 'C6H8O7', 'C₆H₈O₇', '77-92-9', 'Acids', 'Anhydrous triprotic organic acid used in citrate buffers and metal chelation.', 192.1200, 3.0000, 'Triprotic acid: 3 ionizable carboxylic acid protons (complete neutralization)', 64.0400, 'PubChem', 'PubChem Compound Summary · Citric acid (CAS 77-92-9)', 1, 0, 0),
  (19, 'Acetic Acid', 'CH3COOH', 'CH3COOH', 'CH₃COOH', '64-19-7', 'Acids', 'Monoprotic weak organic acid (glacial) for TAE/acetate buffers and staining solutions.', 60.0500, 1.0000, 'Monoprotic carboxylic acid: donates 1 H⁺ ion per molecule', 60.0500, 'PubChem', 'PubChem Compound Summary · Acetic acid (CAS 64-19-7)', 1, 0, 0),
  (20, 'Boric Acid', 'H3BO3', 'H3BO3', 'H₃BO₃', '10043-35-3', 'Acids', 'Weak Lewis acid used in TBE electrophoresis buffer and micronutrient stocks.', 61.8300, 1.0000, 'Monobasic Lewis acid in water (accepts 1 OH⁻ ion per molecule)', 61.8300, 'IUPAC', 'IUPAC Standard Atomic Weights (H₃BO₃, MW 61.83 g/mol)', 1, 0, 0),
  (21, 'EDTA Disodium Dihydrate', 'Na2EDTA·2H2O', 'C10H14N2Na2O8.2H2O', 'C₁₀H₁₄N₂Na₂O₈·2H₂O', '6381-92-6', 'Chelators & Detergents', 'Standard divalent cation chelator (Mg²⁺, Ca²⁺, Fe²⁺) for TE, TAE, and iron stocks.', 372.2400, 2.0000, 'Acid-base basis: 2 replaceable H⁺ ions (use n=1 for 1:1 complexometric titration)', 186.1200, 'PubChem', 'PubChem Compound Summary · Disodium EDTA dihydrate (CAS 6381-92-6)', 1, 0, 0),
  (22, 'Sucrose', 'Sucrose', 'C12H22O11', 'C₁₂H₂₂O₁₁', '57-50-1', 'Sugars & Nutrients', 'Disaccharide carbon source for plant tissue culture media and density gradients.', 342.3000, NULL, 'Non-electrolyte carbohydrate (normality not applicable)', NULL, 'PubChem', 'PubChem Compound Summary · Sucrose (CAS 57-50-1)', 1, 0, 0),
  (23, 'D-Glucose', 'Glucose', 'C6H12O6', 'C₆H₁₂O₆', '50-99-7', 'Sugars & Nutrients', 'Anhydrous monosaccharide (dextrose) energy source for microbial and cell culture.', 180.1600, NULL, 'Non-electrolyte carbohydrate (normality not applicable)', NULL, 'PubChem', 'PubChem Compound Summary · D-Glucose (CAS 50-99-7)', 1, 0, 0),
  (24, 'Glycine', 'Glycine', 'C2H5NO2', 'C₂H₅NO₂', '56-40-6', 'Buffers', 'Zwitterionic amino acid used in SDS-PAGE running buffers and plant vitamin mixes.', 75.0700, NULL, 'Zwitterionic amino acid (specify n based on titration endpoint)', NULL, 'PubChem', 'PubChem Compound Summary · Glycine (CAS 56-40-6)', 1, 0, 0),
  (25, 'Urea', 'Urea', 'CH4N2O', 'CH₄N₂O', '57-13-6', 'Chelators & Detergents', 'Chaotropic protein denaturant and nitrogen source for gel electrophoresis.', 60.0600, NULL, 'Non-ionic chaotrope (normality not applicable)', NULL, 'PubChem', 'PubChem Compound Summary · Urea (CAS 57-13-6)', 1, 0, 0),
  (26, 'Sodium Dodecyl Sulfate', 'SDS', 'C12H25NaO4S', 'C₁₂H₂₅NaO₄S', '151-21-3', 'Chelators & Detergents', 'Anionic surfactant used in SDS-PAGE, cell lysis, and nucleic acid extraction.', 288.3800, NULL, 'Anionic detergent (normality rarely applied; prepared in w/v % or M)', NULL, 'PubChem', 'PubChem Compound Summary · Sodium dodecyl sulfate (CAS 151-21-3)', 1, 0, 0),
  (27, 'Ammonium Nitrate', 'NH4NO3', 'NH4NO3', 'NH₄NO₃', '6484-52-2', 'Salts & Electrolytes', 'Primary inorganic nitrogen macronutrient salt in Murashige & Skoog (MS) medium.', 80.0400, NULL, 'Neutral nitrate salt (reaction-dependent for redox/titration)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (NH₄NO₃, MW 80.04 g/mol)', 1, 0, 0),
  (28, 'Potassium Nitrate', 'KNO3', 'KNO3', 'KNO₃', '7757-79-1', 'Salts & Electrolytes', 'Macronutrient source of K⁺ and NO₃⁻ in plant tissue culture and hydroponics.', 101.1000, NULL, 'Neutral nitrate salt (reaction-dependent for redox/titration)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (KNO₃, MW 101.10 g/mol)', 1, 0, 0),
  (29, 'Indole-3-butyric Acid', 'IBA', 'C12H13NO2', 'C₁₂H₁₃NO₂', '133-32-4', 'Plant Growth Regulators', 'Synthetic auxin analog widely used to induce adventitious rooting in micropropagation.', 203.2400, NULL, 'Plant growth regulator prepared in molarity or mg/L stocks', NULL, 'PubChem', 'PubChem Compound Summary · Indole-3-butyric acid (CAS 133-32-4)', 1, 0, 0),
  (30, '1-Naphthaleneacetic Acid', 'NAA', 'C12H10O2', 'C₁₂H₁₀O₂', '86-87-3', 'Plant Growth Regulators', 'Photostable synthetic auxin used in callus induction and plant tissue culture.', 186.2100, NULL, 'Plant growth regulator prepared in molarity or mg/L stocks', NULL, 'PubChem', 'PubChem Compound Summary · 1-Naphthaleneacetic acid (CAS 86-87-3)', 1, 0, 0),
  (31, '6-Benzylaminopurine', 'BAP', 'C12H11N5', 'C₁₂H₁₁N₅', '1214-39-7', 'Plant Growth Regulators', 'Synthetic cytokinin (6-BAP) promoting shoot proliferation and cell division.', 225.2500, NULL, 'Plant growth regulator prepared in molarity or mg/L stocks', NULL, 'PubChem', 'PubChem Compound Summary · 6-Benzylaminopurine (CAS 1214-39-7)', 1, 0, 0),
  (32, 'Kinetin', 'Kinetin', 'C10H9N5O', 'C₁₀H₉N₅O', '525-79-1', 'Plant Growth Regulators', 'Adenine-type cytokinin used with auxins for morphogenesis and shoot regeneration.', 215.2100, NULL, 'Plant growth regulator prepared in molarity or mg/L stocks', NULL, 'PubChem', 'PubChem Compound Summary · Kinetin (CAS 525-79-1)', 1, 0, 0),
  (33, 'Gibberellic Acid', 'GA3', 'C19H22O6', 'C₁₉H₂₂O₆', '77-06-5', 'Plant Growth Regulators', 'Gibberellin phytohormone promoting seed germination, stem elongation, and flowering.', 346.3700, NULL, 'Plant growth regulator prepared in molarity or mg/L stocks', NULL, 'PubChem', 'PubChem Compound Summary · Gibberellic acid (CAS 77-06-5)', 1, 0, 0),
  (34, 'Copper(II) Sulfate Pentahydrate', 'CuSO4·5H2O', 'CuSO4.5H2O', 'CuSO₄·5H₂O', '7758-99-8', 'Micronutrients', 'Essential copper micronutrient salt in MS/Hoagland stocks and Bradford/Biuret assays.', 249.6800, NULL, 'Reaction-dependent (n=2 for Cu²⁺ ionic equivalence; redox varies)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (CuSO₄·5H₂O, MW 249.68 g/mol)', 1, 0, 0),
  (35, 'Zinc Sulfate Heptahydrate', 'ZnSO4·7H2O', 'ZnSO4.7H2O', 'ZnSO₄·7H₂O', '7446-20-0', 'Micronutrients', 'Water-soluble zinc micronutrient salt used in MS and Hoagland nutrient media.', 287.5400, NULL, 'Reaction-dependent (n=2 for divalent Zn²⁺ ionic equivalence)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (ZnSO₄·7H₂O, MW 287.54 g/mol)', 1, 0, 0),
  (36, 'Iron(II) Sulfate Heptahydrate', 'FeSO4·7H2O', 'FeSO4.7H2O', 'FeSO₄·7H₂O', '7782-63-0', 'Micronutrients', 'Ferrous iron source typically chelated with Na₂EDTA in plant culture media.', 278.0100, NULL, 'Reaction-dependent (n=1 for Fe²⁺→Fe³⁺ redox; n=2 for ionic valence)', NULL, 'IUPAC', 'IUPAC Standard Atomic Weights (FeSO₄·7H₂O, MW 278.01 g/mol)', 1, 0, 0);

-- 2. Default single-user workspace settings
INSERT IGNORE INTO user_settings (
  id, researcher_name, researcher_role, dark_mode,
  default_volume_unit, default_mass_unit, api_base_url
) VALUES (
  1, 'Lab Researcher', 'Research Lab Workspace', 0, 'mL', 'g', NULL
);

-- 3. Starter saved templates (2 records)
INSERT IGNORE INTO saved_templates (
  id, name, calc_type, chemical_id, summary_text, inputs_json, is_bookmarked
) VALUES
  (1, 'IAA Plant Growth Stock (1.0 mM)', 'molarity', 2, '17.518 mg in 100 mL · Molarity', '{"chemical_name":"Indole-3-acetic Acid","molecular_formula":"C10H9NO2","molecular_weight":175.18,"molarity":0.001,"volume":100,"volume_unit":"mL"}', 1),
  (2, 'Tris-HCl Buffer Base (1.0 M)', 'molarity', 4, '121.14 g in 1.0 L · Molarity', '{"chemical_name":"Tris Base (Tromethamine)","molecular_formula":"C4H11NO3","molecular_weight":121.14,"molarity":1.0,"volume":1.0,"volume_unit":"L"}', 1);

-- 4. Sample calculation history rows (2 verified reference entries)
INSERT IGNORE INTO calculation_history (
  id, calc_type, title, chemical_id, chemical_name, formula_display,
  inputs_json, result_value, result_unit, secondary_value,
  result_json, steps_json, notes
) VALUES
  (1, 'molarity', 'NaCl 0.1 M Saline Stock', 1, 'Sodium Chloride', 'NaCl', '{"chemical_name":"Sodium Chloride","molecular_formula":"NaCl","molecular_weight":58.44,"molarity":0.1,"volume":500,"volume_unit":"mL"}', 2.922000, 'g', '500 mL', '{"mass_g":2.922,"mass_mg":2922.0,"mass_ug":2922000.0,"volume_ml":500.0,"volume_l":0.5,"formula_used":"Mass (g) = Molarity (M) × Volume (L) × Molecular Weight (g/mol)","summary":"2.9220 g of NaCl in 500 mL for 0.1 M"}', '["Convert volume to liters: 500 mL ÷ 1000 = 0.5 L","Calculate required moles: 0.1 mol/L × 0.5 L = 0.05 mol","Multiply by molecular weight: 0.05 mol × 58.44 g/mol = 2.9220 g","Convert mass to sub-units: 2.9220 g = 2,922.0 mg = 2,922,000 µg","Preparation instruction: Dissolve 2.9220 g NaCl in ~400 mL deionized water and bring final volume to 500 mL."]', 'Verified sample calculation for 0.1 M NaCl.'),
  (2, 'normality', 'Sulfuric Acid 0.5 N Solution', 3, 'Sulfuric Acid', 'H₂SO₄', '{"chemical_name":"Sulfuric Acid","molecular_formula":"H2SO4","molecular_weight":98.08,"normality":0.5,"n_factor":2,"volume":250,"volume_unit":"mL"}', 6.130000, 'g', '250 mL', '{"equivalent_weight":49.04,"mass_g":6.13,"mass_mg":6130.0,"mass_ug":6130000.0,"volume_ml":250.0,"volume_l":0.25,"formula_used":"Mass (g) = Normality (N) × Volume (L) × (Molecular Weight / n-factor)","summary":"6.1300 g of H₂SO₄ in 250 mL for 0.5 N (n = 2)"}', '["Calculate equivalent weight: 98.08 g/mol ÷ 2 = 49.04 g/eq","Convert volume to liters: 250 mL ÷ 1000 = 0.25 L","Calculate equivalents required: 0.5 eq/L × 0.25 L = 0.125 eq","Multiply by equivalent weight: 0.125 eq × 49.04 g/eq = 6.1300 g","Convert mass to sub-units: 6.1300 g = 6,130.0 mg = 6,130,000 µg (always add acid slowly to water with cooling)."]', 'Verified sample calculation (diprotic n=2). Always add acid slowly to water.');
