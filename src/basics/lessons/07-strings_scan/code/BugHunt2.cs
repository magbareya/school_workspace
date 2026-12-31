// This file has one deliberate bug. Expected output: 503
using System;

class Program
{
    public static string RemoveSpaces(string s)
    {
        string res = "";
        for (int i = 0; i < s.Length; i++)
        {
            if (s[i] != ' ')
            {
                res = "" + s[i];
            }
        }
        return res;
    }

    public static void Main()
    {
        Console.WriteLine(RemoveSpaces("5 0 3"));
    }
}
