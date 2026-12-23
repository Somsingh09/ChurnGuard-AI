import React from "react";
import { GraduationCap, Users, Award, Cpu } from "lucide-react";

const TEAM = [
  {
    name: "Som Singh",
    roll: "2412140100060",
    role: "ML & Database Developer",
    course: "B.Tech C.S.E",
  },
  {
    name: "Savita Kumari",
    roll: "2412140100052",
    role: "Backend Developer",
    course: "B.Tech C.S.E",
  },
  {
    name: "Sonali Singh",
    roll: "2412140100062",
    role: "Frontend Developer",
    course: "B.Tech C.S.E",
  },
];

export default function AboutPage() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">About the Project</h2>
        <p className="text-sm text-slate-500">
          Customer Churn Prediction System Using Machine Learning — B.Tech CSE Mini Project
        </p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-lg bg-indigo-50 text-indigo-600">
            <GraduationCap className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-bold text-slate-900 text-lg">
              Department of Computer Science & Engineering
            </h3>
            <p className="text-sm text-slate-600">
              Maa Pateshwari Devi, Rajkiya Engineering College • Dr. A.P.J. Abdul Kalam Technical
              University (AKTU)
            </p>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 flex items-center gap-3">
          <Award className="w-5 h-5 text-indigo-600 shrink-0" />
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Project Guide
            </p>
            <p className="text-base font-bold text-slate-900">
              Mr. Ankit Kumar Bharti <span className="font-normal text-slate-600">(Assistant Professor)</span>
            </p>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        <div className="flex items-center gap-2 font-semibold text-slate-900">
          <Users className="w-5 h-5 text-indigo-600" />
          <h3>Team Members</h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {TEAM.map((member) => (
            <div
              key={member.roll}
              className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2"
            >
              <p className="font-bold text-slate-900 text-base">{member.name}</p>
              <p className="text-xs font-medium text-indigo-600">{member.role}</p>
              <div className="pt-2 border-t border-slate-100 text-xs text-slate-500 space-y-0.5">
                <p>Roll No: {member.roll}</p>
                <p>Course: {member.course}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-3">
        <div className="flex items-center gap-2 font-semibold text-slate-900">
          <Cpu className="w-5 h-5 text-indigo-600" />
          <h3>Technology Stack</h3>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <p className="font-semibold text-slate-900">Machine Learning</p>
            <p className="text-xs text-slate-500 mt-0.5">Scikit-learn, Pandas, Joblib</p>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <p className="font-semibold text-slate-900">Backend & DB</p>
            <p className="text-xs text-slate-500 mt-0.5">FastAPI, Pydantic, SQLite</p>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <p className="font-semibold text-slate-900">Frontend</p>
            <p className="text-xs text-slate-500 mt-0.5">React, Tailwind CSS, Recharts</p>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <p className="font-semibold text-slate-900">Dataset</p>
            <p className="text-xs text-slate-500 mt-0.5">IBM Telco Customer Churn</p>
          </div>
        </div>
      </div>
    </div>
  );
}
