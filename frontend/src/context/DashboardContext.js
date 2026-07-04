import React, { createContext, useEffect, useState } from "react";
import { fetchData } from "../api";

export const DashboardContext = createContext(null);

export const DashboardProvider = ({ children }) => {
  const DEFAULT_REFRESH_MS = 5000;

  // Put something in data to avoid the no connection error at startup
  const [data, setData] = useState({
    refresh_seconds: DEFAULT_REFRESH_MS / 1000,
    endoscopes: [ [], [] ], // DashBoard.jsx accesses [0] and [1]
    column_titles: [],
    etd_errors: [],
  });

  const [interval, setIntervalState] = useState(DEFAULT_REFRESH_MS);
    // refresh after 5 seconds if not given by input

  useEffect(() => {
    const asyncFetchData = async () => {
      const nextData = await fetchData();
      if (!nextData || Object.keys(nextData).length === 0) {
        return;
      }

      setData(nextData);
      if (nextData.refresh_seconds) {
        const nextInterval = Math.max(1000, nextData.refresh_seconds * 1000);
        setIntervalState(nextInterval);
        console.log("Refresh every " +  nextData.refresh_seconds + " seconds");
      }
    };

    asyncFetchData();

    //const intervalId = setInterval(() => {asyncFetchData();}, interval);
    // does this work?
    const intervalId = setInterval(asyncFetchData, interval);

    return () => clearInterval(intervalId);
  }, [interval]);

  return (
    <DashboardContext.Provider
      value={{
        endoscopes: data.endoscopes,
        server_time: data.server_time,
        column_titles: data.column_titles,
        heading: data.heading,
        etd_errors: data.etd_errors,
      }}
    >
      {children}
    </DashboardContext.Provider>
  );
};
