import type {Guide} from './ReportDashboard';
type Summary={score:number|null;coverage:number|null;possible_max:number|null;provisional:boolean};
type Finding={rule_id:string;title:string;category:string;weight:number;status:string;severity:string;confidence:string;confidence_reason:string;recommendation:string;searched_scope:string;evidence:{path:string;line:number|null;excerpt:string;url:string}[]};
export type AiReview={installation_guide?:Guide;model:string|null;findings:{rule_id:string;explanation:string;suggestion:string}[]};
export type AuditReport=Summary&{mode?:'rules'|'ai';ai_error?:string;ai_review?:AiReview;profile?:{kind:string;ecosystems:string[];analysis_scope:string};repository:string;commit:string;engine_version:string;categories:Record<string,Summary>;results:Finding[];limitations:string[];manifest:{tree_complete:boolean;files_inspected:number;paths_discovered:number;skipped:Record<string,string>}};
