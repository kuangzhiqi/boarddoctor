// 在编辑器里探测环境与可用 API。
//
// 用法：
//   lceda-pro open --path "D:/proj/xxx.eprj3"
//   lceda-pro invoke --session <id> --code-file scripts/probe.js
//
// 目的：W2 之前先搞清楚这台机器上到底有哪些类、哪些方法，
// 不要照着网上的老文档猜签名。

const out = { env: {}, project: null, schematics: [], boards: [], api: {}, errors: [] };

function cap(where, err) {
	out.errors.push({ where: where, message: String((err && err.message) || err) });
}

function methodsOf(obj, limit) {
	try {
		return Object.keys(obj)
			.filter(function (k) {
				try {
					return typeof obj[k] === 'function';
				} catch (e) {
					return false;
				}
			})
			.slice(0, limit || 40);
	} catch (e) {
		return ['<无法枚举: ' + e + '>'];
	}
}

try {
	out.env = {
		isClient: eda.sys_Environment.isClient(),
		isHalfOffline: eda.sys_Environment.isHalfOfflineMode(),
		version: eda.sys_Environment.getEditorCurrentVersion()
	};
} catch (e) {
	cap('env', e);
}

try {
	out.project = await eda.dmt_Project.getCurrentProjectInfo();
} catch (e) {
	cap('project', e);
}

try {
	out.schematics = await eda.dmt_Schematic.getAllSchematicInfo();
} catch (e) {
	cap('schematics', e);
}

try {
	out.boards = await eda.dmt_Board.getAllBoardsInfo();
} catch (e) {
	cap('boards', e);
}

try {
	out.projectPaths = await eda.sys_FileSystem.getProjectsPaths();
} catch (e) {
	cap('projectPaths', e);
}

// 关键：看清制造数据类到底暴露了哪些方法
out.api = {
	sch_ManufactureData: methodsOf(eda.sch_ManufactureData),
	sch_Drc: methodsOf(eda.sch_Drc),
	pcb_ManufactureData: methodsOf(eda.pcb_ManufactureData)
};

return out;
