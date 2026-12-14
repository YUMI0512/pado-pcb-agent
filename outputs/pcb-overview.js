// EDA invoke --code-file. Read the active tab only, without opening or saving documents.
const pending = reason => ({status: 'pending', reason});
const copper = layer => layer === 1 || layer === 2 || (layer >= 15 && layer <= 46);

function list(value, label) {
    if (!Array.isArray(value)) throw new Error(label + '读取不完整');
    return value;
}

try {
    const project = await eda.dmt_Project.getCurrentProjectInfo();
    const active = await eda.dmt_SelectControl.getCurrentDocumentInfo();
    const pcb = project?.data?.find(item => item.pcb?.uuid && item.pcb.uuid === active?.uuid)?.pcb;
    if (!pcb || !project.uuid || active.parentProjectUuid !== project.uuid || !active.tabId) {
        return pending('请在目标工程中激活 PCB 图页，等待加载完成后重试。');
    }
    if (!(await eda.dmt_EditorControl.waitForDocumentReady(active.tabId))) {
        return pending('PCB 图页尚未就绪，请稍后重试。');
    }
    const origin = await eda.pcb_Document.getCanvasOrigin();
    if (![origin?.offsetX, origin?.offsetY].every(Number.isFinite)) throw new Error('画布原点缺失');
    const components = list(await eda.pcb_PrimitiveComponent.getAll(), '器件').map(item => ({
        id: item.getState_PrimitiveId(), reference: item.getState_Designator() || null,
        layer: item.getState_Layer(), x: item.getState_X(), y: item.getState_Y()
    }));
    if (components.some(c => !c.id || ![c.x, c.y, c.layer].every(Number.isFinite))) {
        throw new Error('器件位置或标识缺失');
    }
    const networks = list(await eda.pcb_Net.getAllNetsName(), '网络').slice().sort();
    const lines = list(await eda.pcb_PrimitiveLine.getAll(), '直线');
    const byLayer = {};
    let count = 0, minWidth = null, maxWidth = null;
    for (const line of lines) {
        const layer = line.getState_Layer();
        if (!Number.isInteger(layer)) throw new Error('直线图层缺失');
        if (!copper(layer)) continue;
        const width = line.getState_LineWidth();
        if (!Number.isFinite(width) || width <= 0) throw new Error('铜层直线宽度无效');
        byLayer[layer] = (byLayer[layer] || 0) + 1;
        count++;
        minWidth = Math.min(minWidth ?? width, width);
        maxWidth = Math.max(maxWidth ?? width, width);
    }
    // Layer 11 paths only. Do not infer a closed outline or clearance from them.
    const outlinePaths = list(await eda.pcb_PrimitivePolyline.getAll(undefined, 11), '板框折线')
        .map(item => list(item.getState_Polygon().getSource(), '板框路径'));
    const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
    if (current?.tabId !== active.tabId || current.parentProjectUuid !== project.uuid) {
        return pending('读取期间切换了工程或图页，请在目标 PCB 重试。');
    }
    return {
        status: 'read', project: project.friendlyName || project.name,
        pcb: {name: pcb.name, uuid: pcb.uuid}, unit: 'mil',
        canvasOrigin: {x: origin.offsetX, y: origin.offsetY},
        componentCount: components.length, components, networkCount: networks.length, networks,
        copperLines: {count, byLayer, minWidth, maxWidth}, outlinePaths
    };
} catch (error) {
    return pending('工程概览读取失败，请确认图页已加载后重试。' + (error.message || String(error)));
}
