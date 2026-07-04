import React, { useContext } from "react";
import Logo from "../../assets/Logo.svg";
import Warning from "../../assets/Warning.svg";
import { DashboardContext } from "../../context/DashboardContext";

function Header() {
  const { server_time, heading, etd_errors } = useContext(DashboardContext);

  return (
    <div className="flex justify-between h-20 text-[32px] font-semibold">
      <div className="flex mx-8 mt-6 w-2/5">
        <div>
          <img src={Logo} alt="Logo" />
        </div>
        <div className="text-sanaGray-100 mx-8">
          {heading}
        </div>
      </div>

      <div className="flex gap-6">
        {
          etd_errors.map((ee) => (
            <div className="flex" key={ee}>
              <div className="flex flex-col w-12 h-20 rounded-bl-lg bg-errorLight">
                <div className="p-2 text-base text-center">{ee.substring(0,3)}</div>
                <div className="leading-4 text-4xl text-center">{ee.slice(-1)}</div>
              </div>
              <div className="w-20 h-20 rounded-br-lg bg-errorDark p-4">
                <img src={Warning} alt="Warn" />
              </div>
            </div>
         ))
        }
      </div>

      <div className="text-sanaGray-600 text-right mt-6 mx-8 w-2/5">
        {server_time}
      </div>
    </div>
  );
}

export default Header;
