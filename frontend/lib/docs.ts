export type DocDef = {
  type: string;
  title: string;
  description: string;
  path: string;
  needsPlan: boolean;
  waitText: string;
  filename: string;
  price: number;
};

export const DOCS: DocDef[] = [
  {
    type: "learning_plan",
    title: "Learning Plan",
    description: "Week-by-week plan for the unit.",
    path: "learning-plan",
    needsPlan: false,
    waitText: "This can take 1 to 2 minutes. Please keep this page open.",
    filename: "Learning_Plan.docx",
    price: 50,
  },
  {
    type: "session_plans",
    title: "Session Plans",
    description: "One full session plan per lesson.",
    path: "session-plans",
    needsPlan: true,
    waitText: "This can take several minutes for a full unit. Please keep this page open.",
    filename: "Session_Plans.docx",
    price: 20,
  },
  {
    type: "record_of_work",
    title: "Record of Work",
    description: "KSTVET form pre-filled from your plan",
    path: "record-of-work",
    needsPlan: true,
    waitText: "Just a moment...",
    filename: "Record_of_Work.docx",
    price: 20,
  },
  {
    type: "training_notes",
    title: "Training Notes",
    description: "Detailed notes for every lesson",
    path: "training-notes",
    needsPlan: true,
    waitText: "This can take several minutes for a full unit. Please keep this page open.",
    filename: "Training_Notes.docx",
    price: 40,
  },
  {
    type: "assessment_bundle",
    title: "Assessment Bundle",
    description: "Written test, marking scheme & checklist",
    path: "assessment-bundle",
    needsPlan: true,
    waitText: "This can take 2 to 3 minutes. Please keep this page open.",
    filename: "Assessment_Bundle.docx",
    price: 18,
  },
];
