// 导出网表与 BOM。
//
// 用法：
//   lceda-pro invoke --session <id> --code-file scripts/export_netlist.js \
//     --args '{"schematic":"P1"}'
//
// 返回：
//   { schematic, netlist: {name,size,text}|null, bom: {name,size,text}|null, errors: [] }
//
// 说明：W2 阶段这个脚本是"探测式"实现——真实签名以本机 doc api 为准，
// 所以每步都包了 try/catch，失败也把原因带回来，方便下一步调整。

const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const out = { schematic: args.schematic || null, netlist: null, bom: null, errors: [] };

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

async function pack(label, blob) {
	if (!blob) return null;
	const text = await readText(blob);
	return { name: blob.name || label, size: blob.size || text.length, text: text };
}

// 1. 确定原理图名
if (!out.schematic) {
	try {
		const info = await eda.dmt_Project.getCurrentProjectInfo();
		const schs = await eda.dmt_Schematic.getAllSchematicInfo();
		if (Array.isArray(schs) && schs.length) {
			out.schematic = schs[0].name || schs[0].schematicName || null;
			out.schematicCandidates = schs.map(function (s) {
				return s.name || s.schematicName;
			});
		}
		out.projectInfo = info;
	} catch (e) {
		cap('resolveSchematic', e);
	}
}

// 2. 网表
try {
	const file = await eda.sch_ManufactureData.getNetlistFile(out.schematic);
	out.netlist = await pack('netlist', file);
} catch (e) {
	cap('getNetlistFile', e);
}

// 3. BOM
try {
	const file = await eda.sch_ManufactureData.getBomFile(out.schematic);
	out.bom = await pack('bom', file);
} catch (e) {
	cap('getBomFile', e);
}

// 4. DRC
try {
	out.drc = await eda.sch_Drc.check(true, false, false);
} catch (e) {
	cap('sch_Drc.check', e);
}

return out;
