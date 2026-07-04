import React, { useContext } from "react";
import { DashboardContext } from "../../context/DashboardContext";
import Column from "../Column";
import Header from "../Header";

const Dashboard = () => {
  const { endoscopes } = useContext(DashboardContext);

  return ( endoscopes ? (
    <div className="flex flex-col">
      <div className="bg-errorLight h-2 w-screen"></div>
      <Header />
      <div className="flex justify-between mt-6">
        <Column endoscopes={endoscopes[0]} />
        <Column endoscopes={endoscopes[1]} />
      </div>
    </div>
  ) : (
      <div className="flex h-screen w-screen items-center justify-center text-white text-3xl">
        No connection
      </div>
  ));
};

export default Dashboard;
