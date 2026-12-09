// 导出网表 + BOM + DRC（W2 正式版，按 doc api 的真实签名写）。
//
// 用法：
//   lceda-pro invoke --session <id> --code-file scripts/export_netlist.js \
//     --args '{"schematic":"Schematic1"}'
//
// 关键点（来自官方 remarks）：
// - getNetlistFile 取的是"画布重建后"的结果，必须先把图页打开并等
//   waitForAllDocsConsistent 落稳，否则可能拿到旧网表。
// - netlistType 要传枚举值（'Protel2' / 'JLCEDA'），传成员名会抛 INVALID_PARAM。
// - 原理图数据不满足校验时（如引脚编号重复）getNetlistFile 会抛错，要捕获。

const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const MAX_TEXT = 3000000;
// 默认只取 JLCEDA（结构化 JSON，pins 里直接有网络名）；
// 需要 Protel2 做交叉校验时传 args.formats。
const FORMATS = Array.isArray(args.formats) && args.formats.length ? args.formats : ['JLCEDA'];

const out = {
	projectReady: null,
	schematics: [],
	pickedSchematic: null,
	pageUuid: null,
	tabId: null,
	docReady: null,
	consistent: null,
	netlist: {},
	bom: null,
	drc: null,
	errors: []
};

function cap(where, err) {
	out.errors.push({ where: where, message: String((err && err.message) || err) });
}

function readText(blob) {
	return new Promise(function (resolve, reject) {
		const fr = new FileReader();
		fr.onload = function () {
			resolve(String(fr.result));
		};
		fr.onerror = function () {
			reject(new Error('FileReader 读取失败'));
		};
		fr.readAsText(blob);
	});
}

function pack(name, size, text) {
	const truncated = text.length > MAX_TEXT;
	return {
		name: name,
		size: size,
		chars: text.length,
		truncated: truncated,
		text: truncated ? text.slice(0, MAX_TEXT) : text
	};
}

// 1. 等工程树就绪
try {
	out.projectReady = await eda.dmt_Project.waitForReady(undefined, 60000);
} catch (e) {
	cap('waitForReady', e);
}

// 2. 列出原理图与图页
try {
	const list = await eda.dmt_Schematic.getAllSchematicsInfo();
	out.schematics = (list || []).map(function (s) {
		return {
			name: s.name,
			uuid: s.uuid,
			pages: (s.page || []).map(function (p) {
				return { name: p.name, uuid: p.uuid };
			})
		};
	});
} catch (e) {
	cap('getAllSchematicsInfo', e);
}

// 3. 选一张图
try {
	let picked = null;
	if (args.schematic) {
		picked = out.schematics.find(function (s) {
			return s.name === args.schematic;
		});
	}
	if (!picked) picked = out.schematics[0];
	if (picked) {
		out.pickedSchematic = picked.name;
		if (picked.pages.length) out.pageUuid = picked.pages[0].uuid;
	}
} catch (e) {
	cap('pickSchematic', e);
}

// 4. 打开图页并等文档就绪
if (out.pageUuid) {
	try {
		out.tabId = await eda.dmt_EditorControl.openDocument(out.pageUuid);
		out.docReady = await eda.dmt_EditorControl.waitForDocumentReady(out.tabId);
	} catch (e) {
		cap('openDocument', e);
	}
}

// 5. 等画布重建落稳（网表/DRC 都依赖画布）
try {
	out.consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
} catch (e) {
	cap('waitForAllDocsConsistent', e);
}

// 6. 导出网表：两种格式都取一份
for (const fmt of FORMATS) {
	try {
		const file = await eda.sch_ManufactureData.getNetlistFile('boarddoctor_' + fmt, fmt);
		if (file) {
			const text = await readText(file);
			out.netlist[fmt] = pack(file.name, file.size, text);
		} else {
			out.netlist[fmt] = null;
		}
	} catch (e) {
		cap('getNetlistFile:' + fmt, e);
	}
}

// 7. BOM
try {
	const bomFile = await eda.sch_ManufactureData.getBomFile('boarddoctor_bom', 'csv');
	if (bomFile) {
		out.bom = pack(bomFile.name, bomFile.size, await readText(bomFile));
	}
} catch (e) {
	cap('getBomFile', e);
}

// 8. DRC（详细模式，拿数组）
try {
	out.drc = await eda.sch_Drc.check(true, false, true);
} catch (e) {
	cap('sch_Drc.check', e);
}

// 不把长文本塞进返回值以外的位置，保持结构清晰
return out;
