/** Block diagrams drawn by BlockDiagram.astro: absolute coordinates, bilingual labels ("\n" breaks a line). */
type L = { en: string; vi: string };
export interface Box { x: number; y: number; w: number; h: number; t: L; accent?: boolean }
export interface Arrow { pts: [number, number][]; label?: L; lx?: number; ly?: number }
export interface Spec { w: number; h: number; title: L; desc: L; boxes: Box[]; arrows: Arrow[] }

const b = (x: number, y: number, w: number, h: number, en: string, vi: string, accent = false): Box => ({ x, y, w, h, t: { en, vi }, accent });
const a = (pts: [number, number][], en?: string, vi?: string, lx?: number, ly?: number): Arrow =>
  ({ pts, ...(en ? { label: { en, vi: vi ?? en }, lx: lx ?? pts[0]![0], ly: ly ?? pts[0]![1] - 6 } : {}) });

export const SPECS: Record<string, (scrub: string[]) => Spec> = {
  analyser: () => ({
    w: 1100, h: 250,
    title: { en: "Analyser data flow", vi: "Luồng dữ liệu của bộ phân tích" },
    desc: { en: "A failing read becomes a bitmap of one partition, then word classes, column pairs, the table e(q), a dynamic programme over partitions and a decision. The second pass writes the steering table and the spare-word addresses.",
      vi: "Một lần đọc lỗi thành bitmap của một phân vùng, rồi lớp của từ, cặp cột, bảng e(q), quy hoạch động trên các phân vùng và quyết định. Lượt hai ghi bảng lái cột và địa chỉ từ dự phòng." },
    boxes: [
      b(10, 30, 150, 70, "Failing read\nf_valid, f_addr,\nf_diff", "Lần đọc lỗi\nf_valid, f_addr,\nf_diff"),
      b(190, 30, 150, 70, "Bitmap of one\npartition\n(its words)", "Bitmap của một\nphân vùng\n(các từ của nó)"),
      b(370, 30, 150, 70, "Word classes\nclean, single,\nmulti per option", "Lớp của từ\nsạch, một lỗi,\nnhiều lỗi theo phương án"),
      b(550, 30, 150, 70, "Column pairs\n(466 options\nfor S = 2)", "Cặp cột\n(466 phương án\ncho S = 2)"),
      b(730, 30, 150, 70, "e(q): ECC words\nfor q spare words", "e(q): số từ nhờ ECC\nvới q từ dự phòng"),
      b(910, 30, 170, 70, "Dynamic programme\nover partitions\nbest_total", "Quy hoạch động\ntrên các phân vùng\nbest_total", true),
      b(910, 150, 170, 70, "Decision:\nbest_total > K ?\nreject / go on", "Quyết định:\nbest_total > K ?\ntừ chối / đi tiếp", true),
      b(550, 150, 300, 70, "Second pass, last partition first:\nsteering entry + spare-word addresses", "Lượt hai, từ phân vùng cuối:\nmục lái cột + địa chỉ từ dự phòng"),
      b(190, 150, 300, 70, "Configuration registers:\nsteering table, spare words", "Thanh ghi cấu hình:\nbảng lái cột, từ dự phòng"),
    ],
    arrows: [a([[160, 65], [190, 65]]), a([[340, 65], [370, 65]]), a([[520, 65], [550, 65]]), a([[700, 65], [730, 65]]),
      a([[880, 65], [910, 65]]), a([[995, 100], [995, 150]]), a([[910, 185], [850, 185]]), a([[550, 185], [490, 185]])],
  }),
  multi: () => ({
    w: 1100, h: 330,
    title: { en: "TRIAD-M: three memories, one analyser", vi: "TRIAD-M: ba bộ nhớ, một bộ phân tích" },
    desc: { en: "A decoder selects one of three memories. Each has its own datapath (ECC, steering) and macro. One shared core (controller, March, enumerator, dynamic programme) works on a virtual address space, and the spare words come from one shared pool.",
      vi: "Bộ giải mã chọn một trong ba bộ nhớ. Mỗi bộ có datapath riêng (ECC, lái cột) và macro riêng. Một lõi dùng chung (điều khiển, March, bộ liệt kê, quy hoạch động) làm việc trên không gian địa chỉ ảo, và các từ dự phòng lấy từ một kho chung." },
    boxes: [
      b(10, 120, 150, 80, "User / BIST\nvirtual address", "Người dùng / BIST\nđịa chỉ ảo"),
      b(200, 120, 150, 80, "Decoder\n(memory select)", "Bộ giải mã\n(chọn bộ nhớ)"),
      b(400, 20, 220, 70, "Datapath 0\nECC + steering", "Datapath 0\nECC + lái cột"),
      b(400, 130, 220, 70, "Datapath 1\nECC + steering", "Datapath 1\nECC + lái cột"),
      b(400, 240, 220, 70, "Datapath 2\nECC + steering", "Datapath 2\nECC + lái cột"),
      b(670, 20, 150, 70, "SRAM macro 0", "Macro SRAM 0"), b(670, 130, 150, 70, "SRAM macro 1", "Macro SRAM 1"), b(670, 240, 150, 70, "SRAM macro 2", "Macro SRAM 2"),
      b(870, 20, 220, 120, "Shared core\nbisr_ctrl, March,\nalloc_enum, alloc_dp", "Lõi dùng chung\nbisr_ctrl, March,\nalloc_enum, alloc_dp", true),
      b(870, 170, 220, 80, "Spare-word pool\n(shared by all three)", "Kho từ dự phòng\n(dùng chung cho ba bộ)", true),
    ],
    arrows: [a([[160, 160], [200, 160]]), a([[350, 160], [375, 160], [375, 55], [400, 55]]), a([[350, 160], [400, 165]]), a([[350, 160], [375, 160], [375, 275], [400, 275]]),
      a([[620, 55], [670, 55]]), a([[620, 165], [670, 165]]), a([[620, 275], [670, 275]]), a([[870, 80], [840, 80], [840, 160], [820, 165]], "controls", "điều khiển", 828, 70),
      a([[980, 140], [980, 170]])],
  }),
  life: (scrub) => ({
    w: 1100, h: 350,
    title: { en: "TRIAD-L: scrubbing and promotion", vi: "TRIAD-L: quét nền và chuyển từ dự phòng" },
    desc: { en: "A second read port feeds the scrub controller, which walks the memory and classifies each correction. A first correction is soft; a second one in the same word promotes it to a spare word through a migration step, within the ECC budget.",
      vi: "Cổng đọc thứ hai nuôi bộ điều khiển quét nền, đi qua bộ nhớ và phân loại mỗi lần sửa. Lần sửa thứ nhất là lỗi mềm; lần thứ hai ở cùng từ thì chuyển sang từ dự phòng qua bước di chuyển, trong ngân sách ECC." },
    boxes: [
      b(10, 20, 170, 70, "User port\nrequests", "Cổng người dùng\nyêu cầu"),
      b(10, 130, 170, 70, "BIST /\nself-repair", "BIST /\ntự sửa"),
      b(230, 60, 200, 110, "triad_ldp\ndatapath: ECC, steering,\nspare words, dirty bit", "triad_ldp\ndatapath: ECC, lái cột,\ntừ dự phòng, bit dirty"),
      b(480, 20, 190, 70, "SRAM macro\nport 0 (read / write)", "Macro SRAM\ncổng 0 (đọc / ghi)"),
      b(480, 130, 190, 70, "SRAM macro\nport 1 (scrub read)", "Macro SRAM\ncổng 1 (đọc quét)"),
      b(720, 20, 370, 130, `scrub_ctrl states:\n${scrub.join("  ")}`, `Các trạng thái scrub_ctrl:\n${scrub.join("  ")}`, true),
      b(720, 190, 370, 70, "Promotion: second correction in a word\n-> migrate to a spare word (budget alarm if > K)", "Chuyển: lần sửa thứ hai trong một từ\n-> di chuyển sang từ dự phòng (báo động nếu > K)", true),
      b(230, 230, 440, 70, "Event FIFO: SOFT, PROMOTED, HARD_ECC, UE  ->  registers / CPU", "FIFO sự kiện: SOFT, PROMOTED, HARD_ECC, UE  ->  thanh ghi / CPU"),
    ],
    arrows: [a([[180, 55], [230, 85]]), a([[180, 165], [230, 150]]), a([[430, 90], [480, 55]]), a([[430, 140], [480, 165]]), a([[670, 165], [720, 120]]),
      a([[905, 150], [905, 190]]), a([[720, 225], [670, 260]]), a([[900, 190], [900, 160]])],
  }),
  soc: () => ({
    w: 1100, h: 340,
    title: { en: "TRIAD-SoC: PicoRV32 on the repaired memory", vi: "TRIAD-SoC: PicoRV32 trên bộ nhớ đã sửa" },
    desc: { en: "An unmodified PicoRV32 sits on a simple bus. Address decoding selects the boot memory (0x0000_0000), the window onto the TRIAD memory (0x1000_0000) through a bridge, the UART (0x2000_0000), the control and status registers (0x3000_0000) and a GPIO port (0x4000_0000).",
      vi: "PicoRV32 nguyên bản nằm trên một bus đơn giản. Bộ giải mã địa chỉ chọn bộ nhớ khởi động (0x0000_0000), cửa sổ vào bộ nhớ TRIAD (0x1000_0000) qua cầu nối, UART (0x2000_0000), thanh ghi điều khiển và trạng thái (0x3000_0000) và cổng GPIO (0x4000_0000)." },
    boxes: [
      b(10, 120, 170, 90, "PicoRV32\n(unmodified)\nRV32I", "PicoRV32\n(nguyên bản)\nRV32I", true),
      b(220, 120, 140, 90, "Address\ndecode", "Giải mã\nđịa chỉ"),
      b(420, 10, 250, 55, "Boot memory 0x0000_0000", "Bộ nhớ khởi động 0x0000_0000"),
      b(420, 85, 250, 55, "Bridge to TRIAD 0x1000_0000", "Cầu nối tới TRIAD 0x1000_0000"),
      b(420, 160, 250, 55, "UART 0x2000_0000", "UART 0x2000_0000"),
      b(420, 235, 250, 55, "CSR 0x3000_0000", "Thanh ghi CSR 0x3000_0000"),
      b(420, 295, 250, 40, "GPIO 0x4000_0000", "GPIO 0x4000_0000"),
      b(730, 85, 360, 110, "triad_life_top\nBIST + repair + scrub\nSRAM with injected faults", "triad_life_top\nBIST + sửa + quét nền\nSRAM có lỗi được chèn", true),
      b(730, 235, 360, 55, "start BIST / scrub, K, events,\nsignature, status", "khởi động BIST / quét, K, sự kiện,\nchữ ký, trạng thái"),
    ],
    arrows: [a([[180, 165], [220, 165]]), a([[360, 165], [390, 165], [390, 38], [420, 38]]), a([[360, 165], [390, 165], [390, 112], [420, 112]]), a([[360, 165], [420, 187]]),
      a([[360, 165], [390, 165], [390, 262], [420, 262]]), a([[360, 165], [390, 165], [390, 315], [420, 315]]), a([[670, 112], [730, 130]]), a([[670, 262], [730, 262]]), a([[910, 235], [910, 195]])],
  }),
};
