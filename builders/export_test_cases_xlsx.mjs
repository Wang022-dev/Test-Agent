import fs from "node:fs/promises";
import { pathToFileURL } from "node:url";

const [, , payloadPath, outputPath, previewDir, artifactToolPath] = process.argv;

if (!payloadPath || !outputPath || !previewDir || !artifactToolPath) {
  throw new Error(
    "Usage: node export_test_cases_xlsx.mjs <payload.json> <output.xlsx> <preview_dir> <artifact_tool_path>",
  );
}

const { SpreadsheetFile, Workbook } = await import(
  pathToFileURL(artifactToolPath).href
);

const payload = JSON.parse(await fs.readFile(payloadPath, "utf8"));
await fs.mkdir(previewDir, { recursive: true });

const workbook = Workbook.create();
const summarySheet = workbook.worksheets.add("Run Summary");
const casesSheet = workbook.worksheets.add("Test Cases");
const reviewSheet = workbook.worksheets.add("Review Findings");

summarySheet.showGridLines = false;
casesSheet.showGridLines = false;
reviewSheet.showGridLines = false;

buildSummarySheet(summarySheet, payload);
buildCasesSheet(casesSheet, payload.test_cases);
buildReviewSheet(reviewSheet, payload);

const inspectSummary = await workbook.inspect({
  kind: "table",
  sheetId: "Run Summary",
  range: "A1:F18",
  include: "values,formulas",
  tableMaxRows: 18,
  tableMaxCols: 6,
});

const formulaScan = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
});

const summaryPreview = await workbook.render({
  sheetName: "Run Summary",
  autoCrop: "all",
  scale: 1,
  format: "png",
});
await fs.writeFile(
  `${previewDir}/run_summary.png`,
  new Uint8Array(await summaryPreview.arrayBuffer()),
);

const casesPreview = await workbook.render({
  sheetName: "Test Cases",
  range: "A1:K22",
  scale: 1,
  format: "png",
});
await fs.writeFile(
  `${previewDir}/test_cases.png`,
  new Uint8Array(await casesPreview.arrayBuffer()),
);

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);

console.log(
  JSON.stringify(
    {
      outputPath,
      previewDir,
      inspectSummary: inspectSummary.ndjson,
      formulaScan: formulaScan.ndjson,
    },
    null,
    2,
  ),
);

function buildSummarySheet(sheet, payload) {
  sheet.getRange("A1:F1").merge();
  sheet.getRange("A1").values = [["Test Case Planning Agent Run Summary"]];
  sheet.getRange("A3:B12").values = [
    ["Run ID", payload.run_id],
    ["Request ID", payload.request_meta.request_id],
    ["Requirement", payload.request_meta.requirement_title],
    ["Product", payload.request_meta.product],
    ["Domain", payload.request_meta.domain],
    ["Release Version", payload.request_meta.release_version],
    ["Owner", payload.request_meta.owner],
    ["Tags", payload.request_meta.tags.join(", ")],
    ["Point Gate", payload.point_gate.status],
    ["Case Gate", payload.case_gate.status],
  ];

  sheet.getRange("D3:E10").values = [
    ["Metric", "Value"],
    ["Draft Point Count", payload.draft_point_count],
    ["Final Point Count", payload.final_point_count],
    ["Final Case Count", payload.final_case_count],
    ["Point Review Score", payload.point_gate.score],
    ["Point Gate Threshold", payload.point_gate.threshold],
    ["Case Review Score", payload.case_gate.score],
    ["Case Gate Threshold", payload.case_gate.threshold],
  ];

  sheet.getRange("A14:F14").merge();
  sheet.getRange("A14").values = [["Business Summary"]];
  sheet.getRange("A15:F16").merge();
  sheet.getRange("A15").values = [[payload.business_brief.summary]];

  sheet.getRange("A1:F1").format = {
    fill: "#0F4C5C",
    font: { bold: true, color: "#FFFFFF", size: 16, name: "Aptos Display" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
  };
  sheet.getRange("A14:F14").format = {
    fill: "#E8F1F5",
    font: { bold: true, color: "#0F4C5C" },
  };
  sheet.getRange("A3:A12").format = {
    fill: "#E8F1F5",
    font: { bold: true },
  };
  sheet.getRange("D3:E3").format = {
    fill: "#0F4C5C",
    font: { bold: true, color: "#FFFFFF" },
  };
  sheet.getRange("D4:E10").format.borders = {
    preset: "all",
    style: "thin",
    color: "#D1D5DB",
  };
  sheet.getRange("A3:B12").format.borders = {
    preset: "all",
    style: "thin",
    color: "#D1D5DB",
  };
  sheet.getRange("A15:F16").format = {
    wrapText: true,
    verticalAlignment: "top",
    borders: { preset: "outside", style: "thin", color: "#D1D5DB" },
  };

  sheet.freezePanes.freezeRows(2);
  sheet.getRange("A1:F18").format.font.name = "Aptos";
  sheet.getRange("A:A").format.columnWidth = 22;
  sheet.getRange("B:B").format.columnWidth = 30;
  sheet.getRange("D:E").format.columnWidth = 20;
  sheet.getRange("A15:F16").format.rowHeight = 42;
}

function buildCasesSheet(sheet, testCases) {
  const header = [[
    "Case ID",
    "Module",
    "Title",
    "Priority",
    "Preconditions",
    "Steps",
    "Expected Results",
    "Source Point",
    "Tags",
    "Review Status",
    "Review Comment",
  ]];

  const rows = testCases.map((item) => [
    item.case_id,
    item.module,
    item.title,
    item.priority,
    item.preconditions.join("\n"),
    item.steps.join("\n"),
    item.expected_results.join("\n"),
    item.source_point_id,
    item.tags.join(", "),
    item.review_status,
    item.review_comment,
  ]);

  const totalRows = rows.length + 1;
  sheet.getRangeByIndexes(0, 0, totalRows, 11).values = [...header, ...rows];
  sheet.getRange(`A1:K${totalRows}`).format.font.name = "Aptos";
  sheet.getRange("A1:K1").format = {
    fill: "#1D3557",
    font: { bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
  };
  sheet.getRange(`A2:K${totalRows}`).format = {
    wrapText: true,
    verticalAlignment: "top",
  };
  sheet.getRange(`A1:K${totalRows}`).format.borders = {
    preset: "all",
    style: "thin",
    color: "#D1D5DB",
  };
  sheet.getRange(`D2:D${totalRows}`).conditionalFormats.add("cellIs", {
    operator: "equal",
    formula: '"P0"',
    format: {
      fill: "#FDE68A",
      font: { bold: true, color: "#7C2D12" },
    },
  });
  sheet.getRange(`J2:J${totalRows}`).conditionalFormats.add("cellIs", {
    operator: "equal",
    formula: '"reviewed"',
    format: {
      fill: "#DCFCE7",
      font: { color: "#166534" },
    },
  });
  sheet.getRange(`D2:D${totalRows}`).dataValidation = {
    rule: { type: "list", values: ["P0", "P1", "P2"] },
  };
  sheet.getRange(`J2:J${totalRows}`).dataValidation = {
    rule: { type: "list", values: ["draft", "reviewed", "manual_review"] },
  };

  sheet.freezePanes.freezeRows(1);
  sheet.getRange("A:A").format.columnWidth = 14;
  sheet.getRange("B:B").format.columnWidth = 18;
  sheet.getRange("C:C").format.columnWidth = 38;
  sheet.getRange("D:D").format.columnWidth = 10;
  sheet.getRange("E:G").format.columnWidth = 42;
  sheet.getRange("H:H").format.columnWidth = 14;
  sheet.getRange("I:I").format.columnWidth = 22;
  sheet.getRange("J:J").format.columnWidth = 15;
  sheet.getRange("K:K").format.columnWidth = 32;

  if (rows.length > 0) {
    sheet.tables.add(`A1:K${totalRows}`, true, "TestCasesTable");
  }
}

function buildReviewSheet(sheet, payload) {
  const rows = [["Stage", "Severity", "Title", "Detail", "Suggestion"]];
  appendFindings(rows, payload.point_review);
  appendFindings(rows, payload.case_review);

  sheet.getRangeByIndexes(0, 0, rows.length, 5).values = rows;
  sheet.getRange(`A1:E${rows.length}`).format.font.name = "Aptos";
  sheet.getRange("A1:E1").format = {
    fill: "#6C757D",
    font: { bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
  };
  sheet.getRange(`A1:E${rows.length}`).format.borders = {
    preset: "all",
    style: "thin",
    color: "#D1D5DB",
  };
  sheet.getRange(`A2:E${rows.length}`).format = {
    wrapText: true,
    verticalAlignment: "top",
  };
  sheet.getRange("A:A").format.columnWidth = 16;
  sheet.getRange("B:B").format.columnWidth = 12;
  sheet.getRange("C:C").format.columnWidth = 28;
  sheet.getRange("D:E").format.columnWidth = 44;
  sheet.freezePanes.freezeRows(1);
}

function appendFindings(targetRows, review) {
  if (!review.findings.length) {
    targetRows.push([review.stage, "info", "No blocking issues", review.summary, "Keep current checklist"]);
    return;
  }

  for (const finding of review.findings) {
    targetRows.push([
      review.stage,
      finding.severity,
      finding.title,
      finding.detail,
      finding.suggestion,
    ]);
  }
}
