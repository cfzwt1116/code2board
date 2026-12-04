const out = {};
try {
  const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
  out.pcbCount = Array.isArray(pcbs) ? pcbs.length : null;
  out.pcbs = JSON.stringify(pcbs === undefined ? null : pcbs).slice(0, 400);
} catch (e) {
  out.pcbErr = String((e && e.message) || e).slice(0, 150);
}
try {
  const boards = await eda.dmt_Board.getAllBoardsInfo();
  out.boardCount = Array.isArray(boards) ? boards.length : null;
  out.boards = JSON.stringify(boards === undefined ? null : boards).slice(0, 300);
} catch (e) {
  out.boardErr = String((e && e.message) || e).slice(0, 150);
}

if (!out.pcbCount) {
  try {
    out.createdBoard = await eda.dmt_Board.createBoard();
  } catch (e) {
    out.boardCreateErr = String((e && e.message) || e).slice(0, 150);
  }
  try {
    out.createdPcb = await eda.dmt_Pcb.createPcb("Board1");
  } catch (e) {
    out.pcbCreateErr = String((e && e.message) || e).slice(0, 150);
  }
  try {
    const after = await eda.dmt_Pcb.getAllPcbsInfo();
    out.pcbCountAfter = Array.isArray(after) ? after.length : null;
    out.pcbsAfter = JSON.stringify(after === undefined ? null : after).slice(0, 400);
  } catch (e) {}
}
return out;
