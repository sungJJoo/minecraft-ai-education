// 붙여 넣는 정답 코드(copy_code.py)를 흉내 낸 MakeCode API로 실행해 놓인 블록을 돌려주는 검사 도구
const { js, cases, blocks } = JSON.parse(require("fs").readFileSync(0, "utf8"))
const code = js.replace(/: number/g, "")
const ID = { REDSTONE_BLOCK: "redstone_block", PLANKS_OAK: "oak_planks", GLOWSTONE: "glowstone", DIAMOND_BLOCK: "diamond_block",
    GOLD_BLOCK: "gold_block", LAPIS_LAZULI_BLOCK: "lapis_block", EMERALD_BLOCK: "emerald_block" }
const C = { FORWARD: "F", UP: "U", DOWN: "D", NORTH: -180, EAST: -90, SOUTH: 0, WEST: 90 }
const STEP = { "-180": [0, -1], "-90": [1, 0], "0": [0, 1], "90": [-1, 0] }
const norm = d => ((d + 180) % 360 + 360) % 360 - 180
const world0 = new Map(blocks.map(([x, y, z, b]) => [`${x},${y},${z}`, b]))

function run({ room, start, look, mode }) {
    const placedMap = new Map(), placed = [], chats = {}, items = {}
    let me = start.slice(), a = [0, 1, 0], deg = norm(-180), slot = 1
    const get = p => placedMap.get(p.join()) || world0.get(p.join()) || "air"
    const abs = (p, from) => p.rel ? p.v.map((v, i) => v + from[i]) : p.v
    const put = (b, p, byAgent) => { placedMap.set(p.join(), b); placed.push([...p, b, byAgent]) }
    const free = p => { if (get(p) !== "air") throw Error(`막힘 ${p} ${get(p)}`); return p }
    const ahead = () => { const [x, z] = STEP[deg]; return [a[0] + x, a[1], a[2] + z] }
    const api = {
        ...C, ...Object.fromEntries(Object.keys(ID).map(k => [k, ID[k]])),
        TurnDirection: { Left: -90, Right: 90 }, AgentDetection: { Block: 1 }, loops: { pause() { } },
        pos: (...v) => ({ rel: true, v }), world: (...v) => ({ v }),
        player: { onChat: (n, f) => { chats[n] = f }, teleport: p => { me = free(abs(p, me)) } },
        blocks: { place: (b, p) => put(b, abs(p, me), false), testForBlock: (b, p) => get(abs(p, me)) === b },
        agent: {
            setItem: (b, n, s) => { items[s] = b }, setSlot: s => { slot = s },
            teleportToPlayer: () => { a = me.slice(); deg = look === 180 ? -180 : look },
            teleport: (p, d) => { a = abs(p, mode === "agent_relative" ? a : me); if (mode !== "dir_ignored") deg = d },
            getOrientation: () => deg, turn: t => { deg = norm(deg + t) },
            move: (d, n) => { for (let i = 0; i < n; i++) a = free(d === "F" ? ahead() : [a[0], a[1] + (d === "U" ? 1 : -1), a[2]]) },
            detect: () => get(ahead()) !== "air",
            place: () => put(items[slot], free([a[0], a[1] - 1, a[2]]), true),
        },
    }
    new Function(...Object.keys(api), code)(...Object.values(api))
    if (Object.keys(chats).length !== 16) throw Error("방 수가 다름")
    chats[room]()
    return placed
}
console.log(JSON.stringify(cases.map(c => { try { return run(c) } catch (e) { return String(e) } })))
